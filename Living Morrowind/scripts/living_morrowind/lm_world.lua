-- Living Morrowind: which world is this place in?
--
-- Morrowind and its land mods share one outdoor world. The "Cyrodiil for OpenMW" mod
-- (CyrodiilWorld.esm) adds a world of its own in Oblivion's format (up to its version 0.6, also
-- one for every walled city). Coordinates only mean something together with their world, so every
-- place that is remembered (a follower's home, a meeting spot) is stored as a "ref":
--   { cellName, isExterior, position, yaw, ground, key, cyr }
-- key: the world or room ("mw" outdoors in Morrowind); cyr: number of a cell in CyrodiilWorld.esm.
-- Works in global, local and player scripts.

local core  = require('openmw.core')
local types = require('openmw.types')

local FILE = "CyrodiilWorld.esm"
local W = {}

-- "FormId:0x5" for the sixth content file: what the ids of everything in that file begin with.
local prefix = nil
local function filePrefix()
    if prefix == nil then
        prefix = false
        pcall(function() prefix = tostring(core.getFormId(FILE, 0x23777)):lower():sub(1, -7) end)
    end
    return prefix
end

-- The number of a record in CyrodiilWorld.esm, or nil for anything else.
function W.numberOf(id)
    local p = filePrefix()
    if not p or id == nil then return nil end
    local s = tostring(id):lower()
    if #s ~= #p + 6 or s:sub(1, #p) ~= p then return nil end
    return tonumber(s:sub(-6), 16)
end

function W.isCyrodiil(cell)
    if not cell then return false end
    local yes = false
    pcall(function() yes = W.numberOf(cell.isExterior and cell.worldSpaceId or cell.id) ~= nil end)
    return yes
end

-- One name per world outdoors, one per room indoors.
function W.key(cell)
    if not cell then return nil end
    local key = nil
    pcall(function()
        local n = W.numberOf(cell.isExterior and cell.worldSpaceId or cell.id)
        if n then key = string.format("cyr:%06x", n)
        elseif cell.isExterior then key = "mw"
        else key = "in:" .. string.lower(cell.name or "") end
    end)
    return key
end

-- Since Cyrodiil 0.7 the cities stand in the open country, at the same coordinates as before, and
-- their old worlds are empty. The mod lists those in cities.lua; older versions don't have the file.
local COUNTRY_CELL = 0x23777
local oldLands = nil
local function isOldLand(key)
    if oldLands == nil then
        oldLands = {}
        pcall(function()
            local cities = require('scripts.cyrodiil.cities')
            for land in pairs(cities.lands) do oldLands["cyr:" .. land] = true end
            COUNTRY_CELL = cities.country or COUNTRY_CELL
        end)
    end
    return oldLands[key] == true
end

-- Refs in saves from before 1.4.0 have no key; they are all in Morrowind's format.
-- A place remembered in a city's old world is now in the open country.
function W.refKey(ref)
    if not ref then return nil end
    if ref.key then return isOldLand(ref.key) and "cyr:00003c" or ref.key end
    if ref.isExterior then return "mw" end
    return "in:" .. string.lower(ref.cellName or "")
end

function W.ref(cell, position, yaw)
    return {
        cellName   = cell.isExterior and "" or cell.name,
        isExterior = cell.isExterior,
        position   = position,
        yaw        = yaw,
        key        = W.key(cell),
        cyr        = W.numberOf(cell.id),
    }
end

function W.at(cell, ref)
    local key = W.key(cell)
    return key ~= nil and key == W.refKey(ref)
end

function W.sameSpace(cellA, cellB)
    local a = W.key(cellA)
    return a ~= nil and a == W.key(cellB)
end

-- The Imperial City's districts lie side by side with high walls between them, and only doors lead
-- through. Which part a position is in: a name or number, "outside" the city, or nil anywhere else.
-- The same figures are in cyrodiil_world.py and in the Cyrodiil mod's crowd.lua.
local IC_X, IC_Y, IC_PALACE, IC_WALL = 28672, 63424, 4450, 9500
local IC_ISLES = { { "university", 37952, 47328, 3300 }, { "prison", 37440, 78592, 3300 } }
function W.district(cell, position)
    if not cell or not cell.isExterior or not position or W.key(cell) ~= "cyr:00003c" then return nil end
    for _, i in ipairs(IC_ISLES) do
        if (position.x - i[2]) ^ 2 + (position.y - i[3]) ^ 2 < i[4] ^ 2 then return i[1] end
    end
    local x, y = position.x - IC_X, position.y - IC_Y
    local r = math.sqrt(x * x + y * y)
    if r < IC_PALACE then return "palace" end
    if r > IC_WALL then return "outside" end
    return math.floor((math.deg((math.atan2 or math.atan)(y, x)) + 30) % 360 / 60)
end

-- Two objects on different sides of a wall of the Imperial City?
function W.walledOff(a, b)
    local da, db = W.district(a.cell, a.position), W.district(b.cell, b.position)
    return da ~= nil and db ~= nil and da ~= db
end

-- What to give object:teleport() for a ref (global scripts only; pass openmw.world).
-- nil if the place no longer exists, for example because the Cyrodiil mod was removed.
function W.cellOf(world, ref)
    if W.refKey(ref):sub(1, 4) == "cyr:" then
        local cell = nil
        if isOldLand(ref.key) then   -- any cell of the open country: the position picks the right one
            pcall(function() cell = world.getCellById(core.getFormId(FILE, COUNTRY_CELL)) end)
            return cell
        end
        pcall(function() if ref.cyr then cell = world.getCellById(core.getFormId(FILE, ref.cyr)) end end)
        return cell
    end
    return ref.isExterior and "" or ref.cellName
end

-- "0260cd,55,-226,-342,0.0" from the daemon (cyrodiil_world.py), with ",g" for "set down on the ground".
function W.parseSpot(vector3, text)
    local cell, x, y, z, yaw, ground = tostring(text):match("^(%x+),([%d%.%-]+),([%d%.%-]+),([%d%.%-]+),([%d%.%-e]+),?(g?)$")
    if not cell or not tonumber(x) or not tonumber(y) or not tonumber(z) then return nil end
    return tonumber(cell, 16), vector3(tonumber(x), tonumber(y), tonumber(z)), tonumber(yaw) or 0, ground == "g"
end

-- Oblivion's doors are a type of their own. The functions for this door, or nil if it leads nowhere.
function W.teleportDoor(door)
    for _, T in ipairs({ types.Door, types.ESM4Door }) do
        local ok, leads = pcall(function() return T.objectIsInstance(door) and T.isTeleport(door) end)
        if ok and leads then return T end
    end
    return nil
end

return W
