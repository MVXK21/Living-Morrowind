-- Living Morrowind: meet-ups, global side (used by sent_global.lua)
--
-- An NPC who agrees in chat to meet the player somewhere at a certain time gets
-- lm_follower.lua attached in "appointment" mode, which changes nothing about
-- them yet. Shortly before the meeting the NPC leaves (walking out of the
-- player's sight first if the player is with them), is moved to the meeting
-- place (out of the player's view if the player is already there, then walks
-- up), and waits there for a few game hours. Then they go home the way
-- dismissed followers do. If the player never came, the NPC remembers that.
--
-- Places (decided by the daemon, meetups.py):
--   town    a town's centre (a path grid point near the middle of its central cell)
--   inside  just inside a building, where the player appears entering it
--   outside outside a wilderness site's entrance, where the player appears leaving it
--   here    where the player stood when they asked
--   spot    a place in the "Cyrodiil for OpenMW" mod; the daemon sends where to stand

local world    = require('openmw.world')
local types    = require('openmw.types')
local util     = require('openmw.util')
local core     = require('openmw.core')
local lmWorld  = require('scripts.living_morrowind.lm_world')

local FOLLOWER_SCRIPT = "scripts/living_morrowind/lm_follower.lua"
local CELL_SIZE       = 8192
local HOUR            = 3600
local LEAD            = 0.5 * HOUR  -- leave this long before the meeting
local STAY_AFTER_MET  = 2 * HOUR    -- once the player shows up, stay at least this long
local CHECK_INTERVAL  = 1.0
local SEE_DIST        = 3000        -- the player is "with" an NPC within this distance
local MET_DIST        = 1000        -- the player came to the meeting within this distance
local APART_SEC       = 3
local OUTCOME_KEEP    = 3 * 24 * HOUR

local M = {}

-- appointments[actor.id] = { actor, name, phase, kind, label, cells, gx, gy, time, untilTime,
--                            home, spot, metAt, apart, sentHome }
-- phase: "scheduled" -> "departing" -> "waiting" -> "leaving"
local appointments = {}
local outcomes = {}       -- [actor.id] = { status = "missed" | "met", place, time }
local timer = 0

-- Set by sent_global.lua: is this actor a follower right now?
M.isFollower = function(actor) return false end
-- Set by sent_global.lua: take a follower out of the party for a meeting (returns their home),
-- and bring them back in when the player arrives.
M.releaseFollower = function(actor) return nil end
M.rejoin = function(actor) end

local function getPlayer()
    return world.players and world.players[1] or nil
end

local function nameOf(actor)
    local name = actor.recordId
    pcall(function() name = types.NPC.record(actor).name or name end)
    return name
end

local function notify(text)
    local p = getPlayer()
    if p then p:sendEvent("LMF_Notice", { text = text }) end
end

local function now() return world.getGameTime() end

local function clock(t)
    local s = t % (24 * HOUR)
    return string.format("%02d:%02d", math.floor(s / HOUR), math.floor((s % HOUR) / 60))
end

local function whenText(t)
    local days = math.floor(t / (24 * HOUR)) - math.floor(now() / (24 * HOUR))
    if days == 0 then return "today at " .. clock(t) end
    if days == 1 then return "tomorrow at " .. clock(t) end
    local ok, date = pcall(function()
        return require('openmw_aux.calendar').formatGameTime('%A, %e %B', t):gsub("^%s+", "")
    end)
    return (ok and date or ("in " .. days .. " days")) .. " at " .. clock(t)
end

local function pushState()
    local p = getPlayer()
    if not p then return end
    local list, done = {}, {}
    for id, a in pairs(appointments) do
        list[id] = { phase = a.phase, place = a.label, time = a.time, untilTime = a.untilTime }
    end
    local t = now()
    for id, o in pairs(outcomes) do
        if t - (o.time or 0) < OUTCOME_KEEP then done[id] = o else outcomes[id] = nil end
    end
    p:sendEvent("LMM_State", { meetups = list, outcomes = done })
end

local function homeOf(actor)
    return lmWorld.ref(actor.cell, actor.position, actor.rotation:getYaw())
end

-- Is the player near this actor (same cell, within dist)?
local function playerNear(actor, dist)
    local p = getPlayer()
    if not p or not actor or not actor.cell or not p.cell then return false end
    local ok, near = pcall(function()
        if not actor.cell:isInSameSpace(p) or lmWorld.walledOff(actor, p) then return false end
        return (actor.position - p.position):length() < dist
    end)
    return ok and near
end

-- The Cyrodiil mod lets the people of the Imperial City rest (disabled) while the player can't see
-- into their district, and wakes them in time. Someone resting at their spot is just waiting there.
local function resting(actor)
    if actor.enabled ~= false then return false end
    local part = lmWorld.district(actor.cell, actor.position)
    if not part or part == "outside" then return false end
    local p = getPlayer()
    if not p or not p.cell then return true end
    return not lmWorld.sameSpace(p.cell, actor.cell) or lmWorld.walledOff(actor, p)
end

local function forget(a, why)
    if not a then return end
    appointments[a.actor.id] = nil
    pcall(function()
        if a.actor:isValid() and a.actor:hasScript(FOLLOWER_SCRIPT) and not M.isFollower(a.actor) then
            a.actor:removeScript(FOLLOWER_SCRIPT)
        end
    end)
    print("[LIVINGMW_MEET] " .. tostring(a.actor.recordId) .. " " .. (why or "done"))
    pushState()
end

-- ── where exactly ─────────────────────────────────────────────────────────

local function yawOf(transform)
    local yaw = 0
    pcall(function() yaw = transform:getYaw() end)
    return yaw
end

local function teleportDoors(cell)
    local list = {}
    pcall(function()
        for _, d in ipairs(cell:getAll(types.Door)) do
            if types.Door.isTeleport(d) and types.Door.destCell(d) then list[#list + 1] = d end
        end
    end)
    return list
end

-- Just inside an interior: where someone coming in through its main door appears.
local function entryPoint(cell)
    local doors = teleportDoors(cell)
    table.sort(doors, function(x, y)   -- doors to the outdoors first
        return (types.Door.destCell(x).isExterior and 1 or 0) > (types.Door.destCell(y).isExterior and 1 or 0)
    end)
    for _, out in ipairs(doors) do
        local other = types.Door.destCell(out)
        for _, back in ipairs(teleportDoors(other)) do
            local dest = types.Door.destCell(back)
            if dest and not dest.isExterior and string.lower(dest.name or "") == string.lower(cell.name or "") then
                return { cellName = cell.name, isExterior = false, position = types.Door.destPosition(back),
                         yaw = yawOf(types.Door.destRotation(back)) }
            end
        end
    end
    -- No door back in found: the path grid point nearest the first door out, or the door itself.
    local door = doors[1]
    if door then
        local best, bestDist = nil, math.huge
        pcall(function()
            for _, pt in ipairs(cell.pathGrid:getPoints()) do
                local d = (pt.relativePosition - door.position):length()
                if d > 60 and d < bestDist then best, bestDist = pt.relativePosition, d end
            end
        end)
        return { cellName = cell.name, isExterior = false, position = best or door.position, yaw = 0, ground = true }
    end
    return nil
end

-- Outside a site: where someone leaving it through a door to the outdoors appears.
local function exitPoint(cell)
    for _, d in ipairs(teleportDoors(cell)) do
        local dest = types.Door.destCell(d)
        if dest.isExterior then
            return { cellName = "", isExterior = true, position = types.Door.destPosition(d),
                     yaw = yawOf(types.Door.destRotation(d)) }
        end
    end
    return nil
end

local function gridPoints(gx, gy)
    local pts = {}
    pcall(function()
        local cell = world.getExteriorCell(gx, gy)
        local origin = util.vector3(gx * CELL_SIZE, gy * CELL_SIZE, 0)
        for _, pt in ipairs(cell.pathGrid:getPoints()) do pts[#pts + 1] = origin + pt.relativePosition end
    end)
    return pts
end

local function townCentre(gx, gy)
    local centre = util.vector3((gx + 0.5) * CELL_SIZE, (gy + 0.5) * CELL_SIZE, 0)
    local best, bestDist = nil, math.huge
    for _, pt in ipairs(gridPoints(gx, gy)) do
        local d = (util.vector3(pt.x, pt.y, 0) - centre):length()
        if d < bestDist then best, bestDist = pt, d end
    end
    if not best then
        local z = 0
        pcall(function() z = core.land.getHeightAt(centre, world.getExteriorCell(gx, gy)) or 0 end)
        best = util.vector3(centre.x, centre.y, z + 50)
    end
    return { cellName = "", isExterior = true, position = best, yaw = 0, ground = true }
end

local function cellNamed(name)
    local cell = nil
    pcall(function() cell = world.getCellByName(name) end)
    return cell
end

-- The spots in a "spot" message: where to wait first, then places to walk up from.
local function cyrodiilSpots(list)
    local spots = {}
    for _, text in ipairs(list or {}) do
        local num, position, yaw, ground = lmWorld.parseSpot(util.vector3, text)
        local cell = nil
        if num then
            pcall(function() cell = world.getCellById(core.getFormId("CyrodiilWorld.esm", num)) end)
        end
        if cell then
            local spot = lmWorld.ref(cell, position, yaw)
            spot.ground = ground or nil
            spots[#spots + 1] = spot
        end
    end
    return spots
end

local function resolveSpot(a)
    if a.spot then return a.spot end
    if a.kind == "spot" then return cyrodiilSpots(a.cells)[1] end
    if a.kind == "town" and a.gx then
        return townCentre(a.gx, a.gy)
    end
    if a.kind == "outside" then
        for _, name in ipairs(a.cells or {}) do
            local cell = cellNamed(name)
            local spot = cell and exitPoint(cell)
            if spot then return spot end
        end
    end
    for _, name in ipairs(a.cells or {}) do
        local cell = cellNamed(name)
        local spot = cell and entryPoint(cell)
        if spot then return spot end
    end
    return nil
end

-- Somewhere near the spot that the player can't see, to walk up from.
local function approachFor(spot, p, a)
    if not p or not p.cell then return spot end
    if lmWorld.refKey(spot):sub(1, 4) == "cyr:" then
        -- No path grids there. In a city, take a doorway out of the player's sight; anywhere
        -- else the spot is a doorway itself, so stepping out of it looks right.
        if not lmWorld.at(p.cell, spot) or (p.position - spot.position):length() > 4500 then return spot end
        local best, bestDist = spot, math.huge
        for i, from in ipairs(a.kind == "spot" and cyrodiilSpots(a.cells) or {}) do
            local toSpot = (from.position - spot.position):length()
            if i > 1 and (from.position - p.position):length() > 1800 and toSpot < bestDist then best, bestDist = from, toSpot end
        end
        return best
    end
    if not spot.isExterior then
        if lmWorld.at(p.cell, spot) then
            local cell = cellNamed(spot.cellName)
            return (cell and entryPoint(cell)) or spot
        end
        return spot
    end
    if not lmWorld.at(p.cell, spot) or (p.position - spot.position):length() > 4500 then return spot end
    local gx, gy = math.floor(spot.position.x / CELL_SIZE), math.floor(spot.position.y / CELL_SIZE)
    local best, bestDist = nil, math.huge
    for dx = -1, 1 do
        for dy = -1, 1 do
            for _, pt in ipairs(gridPoints(gx + dx, gy + dy)) do
                local fromPlayer = (pt - p.position):length()
                local toSpot = (pt - spot.position):length()
                if fromPlayer > 2800 and toSpot < bestDist and toSpot < 7000 then best, bestDist = pt, toSpot end
            end
        end
    end
    if not best then return spot end
    return { cellName = "", isExterior = true, position = best, yaw = 0, ground = true }
end

local function put(actor, spot)
    pcall(function()
        local cell = lmWorld.cellOf(world, spot)
        if not cell then return end
        actor:teleport(cell, spot.position,
                       { rotation = util.transform.rotateZ(spot.yaw or 0), onGround = spot.ground and true or false })
    end)
end

-- ── the steps ─────────────────────────────────────────────────────────────

local function goHome(a)
    a.phase = "leaving"
    a.actor:sendEvent("LMF_Restore", {})   -- answered with LMM_Restored
    pushState()
end

local function arrive(a)
    local spot = resolveSpot(a)
    if not spot then
        print("[LIVINGMW_MEET] No spot found for " .. tostring(a.label) .. "; " .. a.actor.recordId .. " stays home")
        goHome(a)
        return
    end
    a.spot = spot
    put(a.actor, approachFor(spot, getPlayer(), a))
    a.actor:sendEvent("LMF_SetMode", { mode = "meet", owner = "meet", spot = spot })
    a.phase = "waiting"
    a.apart = 0
    print("[LIVINGMW_MEET] " .. a.actor.recordId .. " arrived at " .. tostring(a.label))
    pushState()
end

local function finish(a)
    outcomes[a.actor.id] = { status = a.metAt and "met" or "missed", place = a.label, time = a.time }
    if playerNear(a.actor, SEE_DIST + 1000) then
        a.phase = "leaving"
        a.sentHome = false
        a.actor:sendEvent("LMF_SetMode", { mode = "dismiss", owner = "meet" })   -- walks off, then LMM_ReadyToGo
        pushState()
    else
        goHome(a)
    end
end

local function endTime(a)
    if a.metAt then return math.max(a.untilTime, a.metAt + STAY_AFTER_MET) end
    return a.untilTime
end

local function upkeep(step)
    local t = now()
    local p = getPlayer()
    for id, a in pairs(appointments) do
        local actor = a.actor
        if not actor or not actor:isValid() then
            appointments[id] = nil
            pushState()
        elseif types.Actor.isDead(actor) then
            forget(a, "died before the meeting")
        elseif a.phase == "scheduled" then
            if t >= a.untilTime then
                -- Time skipped past the whole meeting (rest, travel): they were there and left.
                outcomes[id] = { status = "missed", place = a.label, time = a.time }
                forget(a, "missed: the meeting time passed")
            elseif t >= a.time - LEAD then
                if playerNear(actor, SEE_DIST) then
                    a.phase = "departing"
                    a.apart = 0
                    actor:sendEvent("LMF_SetMode", { mode = "depart", owner = "meet" })
                    notify(a.name .. " leaves to meet you at " .. a.label .. ".")
                    pushState()
                else
                    arrive(a)
                end
            end
        elseif a.phase == "departing" then
            if not playerNear(actor, SEE_DIST) then
                a.apart = (a.apart or 0) + step
                if a.apart >= APART_SEC then arrive(a) end
            elseif t >= a.time + HOUR then
                arrive(a)   -- took too long getting out of sight
            end
        elseif a.phase == "waiting" then
            local rejoined = false
            if not a.metAt and p and playerNear(actor, MET_DIST) then
                a.metAt = t
                print("[LIVINGMW_MEET] The player met " .. actor.recordId .. " at " .. tostring(a.label))
                if a.rejoin then
                    -- A companion sent on ahead: back in the party (sent_followers takes over).
                    M.rejoin(actor)
                    rejoined = appointments[id] == nil
                end
            end
            if rejoined then
                -- nothing more to do for this one
            elseif t >= endTime(a) then
                finish(a)
            elseif a.spot then
                -- Another mod disabled or moved them (schedules): put them back while nobody watches.
                local moved = (actor.enabled == false and not resting(actor)) or not lmWorld.at(actor.cell, a.spot)
                    or (actor.position - a.spot.position):length() > 6000
                if moved and not playerNear(actor, SEE_DIST) then
                    put(actor, a.spot)
                    actor:sendEvent("LMF_SetMode", { mode = "meet", owner = "meet", spot = a.spot })
                end
            end
        elseif a.phase == "leaving" and not a.sentHome and not playerNear(actor, SEE_DIST + 1000) then
            a.apart = (a.apart or 0) + step
            if a.apart >= APART_SEC then
                a.sentHome = true
                goHome(a)
            end
        end
    end
end

-- ── public interface ──────────────────────────────────────────────────────

local function split(s, sep)
    local out = {}
    for part in (s .. sep):gmatch("(.-)" .. sep:gsub("%p", "%%%0")) do out[#out + 1] = part end
    return out
end

local function realLabel(kind, cells, fallback)
    if kind == "spot" then return fallback end
    local cell = cells and cells[1] and cellNamed(cells[1])
    if not cell or not cell.name or cell.name == "" then return fallback end
    if kind == "outside" then return (cell.name:match("^([^,]+)") or cell.name) end
    return cell.name
end

local function schedule(actor, f, homeOverride, rejoin)
    local kind = f[2]
    local a = appointments[actor.id]
    local home = homeOverride or (a and a.home) or homeOf(actor)
    rejoin = rejoin or (a and a.rejoin) or nil
    local cells = (f[8] and f[8] ~= "") and split(f[8], ";") or {}
    a = {
        actor = actor, name = nameOf(actor), phase = "scheduled", kind = kind,
        time = tonumber(f[3]), untilTime = tonumber(f[4]),
        gx = tonumber(f[5]), gy = tonumber(f[6]), cells = cells, home = home, apart = 0, rejoin = rejoin,
    }
    a.label = realLabel(kind, cells, f[7] or "the meeting place")
    if kind == "here" then
        local p = getPlayer()
        if not p then return end
        local cell = p.cell
        a.spot = lmWorld.ref(cell, p.position, p.rotation:getYaw())
        a.label = cell.isExterior and (((cell.name or "") ~= "" and cell.name) or "the spot where you asked") or cell.name
        if a.label == "" or not a.label then a.label = "the spot where you asked" end
    end
    if not a.time or not a.untilTime then return end
    appointments[actor.id] = a
    outcomes[actor.id] = nil
    if actor:hasScript(FOLLOWER_SCRIPT) then
        actor:sendEvent("LMF_SetMode", { mode = "appointment", owner = "meet" })
    else
        actor:addScript(FOLLOWER_SCRIPT, { mode = "appointment", owner = "meet", home = home })
    end
    notify(a.name .. " will meet you at " .. a.label .. ", " .. whenText(a.time) .. ".")
    print(string.format("[LIVINGMW_MEET] %s: %s at %s (%s), game time %d-%d", actor.recordId, kind,
                        tostring(a.label), whenText(a.time), a.time, a.untilTime))
    pushState()
end

M.eventHandlers = {
    -- From the player's chat: { actor, spec } where spec is the daemon's "meetup" field.
    LMM_Command = function(e)
        local actor, spec = e and e.actor, e and e.spec
        if not actor or not spec or not actor:isValid() then return end
        local f = split(spec, "|")
        local a = appointments[actor.id]
        if f[1] == "meet" then
            if M.isFollower(actor) then
                -- A companion sent on ahead: leaves the party until the player arrives.
                local home = M.releaseFollower(actor)
                schedule(actor, f, home, true)
            elseif a and a.phase ~= "scheduled" and a.phase ~= "departing" then
                print("[LIVINGMW_MEET] Ignored a new meeting: " .. actor.recordId .. " is " .. tostring(a.phase))
            else
                schedule(actor, f)
            end
        elseif f[1] == "cancel" then
            if a and (a.phase == "scheduled" or a.phase == "departing") then
                notify("Your meeting with " .. a.name .. " is off.")
                if a.phase == "departing" then
                    a.walkedHome = true   -- still near home: just resume their day where they are
                    goHome(a)
                else
                    forget(a, "meeting called off")
                end
            end
        elseif f[1] == "leave" then
            if a and a.phase == "waiting" then
                a.metAt = a.metAt or now()
                finish(a)
                notify(a.name .. " heads for home.")
            end
        elseif f[1] == "fail" then
            notify(nameOf(actor) .. " couldn't place '" .. tostring(f[2] or "") .. "'. No meeting was set.")
        end
    end,
    LMM_ReadyToGo = function(e)
        local a = e and e.actor and appointments[e.actor.id]
        if not a then return end
        if a.phase == "departing" then
            arrive(a)
        elseif a.phase == "leaving" then
            a.walkedHome = e.walkedHome
            goHome(a)
        end
    end,
    LMM_Restored = function(e)
        local a = e and e.actor and appointments[e.actor.id]
        if not a then return end
        if not a.walkedHome and a.home then put(a.actor, a.home) end
        forget(a, "went home after the meeting")
    end,
    LMM_RequestState = function() pushState() end,
}

-- A follower is being recruited: if they had a meeting, it ends here, and their
-- home stays the one from before the meeting. Returns that home, or nil.
function M.takeOver(actor)
    local a = actor and appointments[actor.id]
    if not a then return nil end
    outcomes[actor.id] = { status = "met", place = a.label, time = a.time }
    appointments[actor.id] = nil
    print("[LIVINGMW_MEET] " .. actor.recordId .. " joins the player; meeting over")
    pushState()
    return a.home
end

function M.onUpdate(dt)
    timer = timer + (dt or 0)
    if timer < CHECK_INTERVAL then return end
    local step = timer
    timer = 0
    local ok, err = pcall(upkeep, step)
    if not ok then print("[LIVINGMW_MEET ERROR] " .. tostring(err)) end
end

function M.onSave()
    local list = {}
    for _, a in pairs(appointments) do list[#list + 1] = a end
    local done = {}
    for id, o in pairs(outcomes) do done[#done + 1] = { id = id, status = o.status, place = o.place, time = o.time } end
    return { appointments = list, outcomes = done }
end

function M.onLoad(data)
    appointments, outcomes = {}, {}
    for _, a in ipairs((data and data.appointments) or {}) do
        if a.actor and a.actor:isValid() then
            a.apart = 0
            appointments[a.actor.id] = a
        end
    end
    for _, o in ipairs((data and data.outcomes) or {}) do
        if o.id then outcomes[o.id] = { status = o.status, place = o.place, time = o.time } end
    end
    pushState()
end

function M.pushState() pushState() end

return M
