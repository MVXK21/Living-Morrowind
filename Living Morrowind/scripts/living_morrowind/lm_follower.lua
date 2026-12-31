-- Living Morrowind: follower behaviour (local script, attached by sent_global.lua)
--
-- Attached to an NPC who agreed in chat to travel with the player, and removed
-- again once they are back home. While attached it:
--   * remembers the NPC's original AI packages and health, to restore later;
--   * keeps the NPC alive: a huge health pool, hits that would kill are cut
--     short, and health is topped up if it ever runs low (OpenMW Lua cannot
--     set a record's essential flag on an existing NPC);
--   * follows or waits, and re-asserts that if another mod (for example
--     Lua NPC Schedule) swaps the AI package;
--   * on dismissal, walks away from the player and asks the global script to
--     send it home once the player can no longer see it.
--
-- Meet-ups (sent_meetups.lua) use it too, with owner "meet": "appointment"
-- changes nothing until it is time to go; "depart" walks out of the player's
-- sight before the NPC is moved to the meeting place; "meet" stands at the
-- meeting spot (walking back to it after a fight or when placed nearby).

local self   = require('openmw.self')
local types  = require('openmw.types')
local core   = require('openmw.core')
local nearby = require('openmw.nearby')
local util   = require('openmw.util')
local I      = require('openmw.interfaces')
local lmWorld = require('scripts.living_morrowind.lm_world')

local BOOSTED_HEALTH  = 50000   -- maximum health while recruited
local HEALTH_FLOOR    = 2000    -- top health back up below this
local KEEPER_INTERVAL = 1.0     -- seconds between checks
local HIDE_MIN_DIST   = 700     -- never vanish closer than this to the player
local HIDE_FAR_DIST   = 3500    -- beyond this the NPC counts as out of view
local VIEW_COS        = 0.55    -- outside about 57 degrees of the player's facing = out of view
local WALK_AWAY_DIST  = 1600
local WALK_HOME_DIST  = 2500    -- walk straight home if home is this close, in the same cell
local STUCK_SECONDS   = 4       -- barely moving this long while walking away = stuck

local state = {
    mode = "follow",       -- "follow", "wait", "returning", "appointment", "meet"
    owner = "follow",      -- which global module reports go to: "follow" or "meet"
    purpose = nil,         -- "depart" while walking off to a meeting
    spot = nil,            -- meeting spot { cellName, isExterior, position }
    changedAI = false,     -- AI packages were changed and need restoring
    packages = nil,        -- original AI packages, active first
    health = nil,          -- { base, current } before the boost
    walkStarted = nil,     -- game time the walk away began
    walkingHome = false,   -- true if walking to the real home position
    home = nil,            -- { cellName, isExterior, position } from the global script
    reported = false,      -- asked the global script to send us home already
}
local timer = 0

local function health() return types.Actor.stats.dynamic.health(self) end

local function player()
    return nearby.players and nearby.players[1] or nil
end

local samePlace = lmWorld.sameSpace   -- two cells
local atPlace   = lmWorld.at          -- a cell and a remembered place (home, meeting spot)

-- ── original state ────────────────────────────────────────────────────────

local function snapshotPackages()
    local list = {}
    pcall(function()
        I.AI.forEachPackage(function(p)
            if p.type == "Wander" then
                local idle = {}   -- keyed idle2..idle9
                if p.idle then for k, v in pairs(p.idle) do idle[k] = v end end
                list[#list + 1] = { type = "Wander", distance = p.distance or 0,
                                    duration = (p.duration or 0) * 3600, idle = idle, isRepeat = p.isRepeat }
            elseif p.type == "Travel" and p.destPosition then
                list[#list + 1] = { type = "Travel", destPosition = p.destPosition, isRepeat = p.isRepeat }
            end
            -- Combat, Follow and Escort packages are situational; they are not restored.
        end)
    end)
    return list
end

local function restorePackages()
    pcall(function() I.AI.removePackages() end)
    for i, p in ipairs(state.packages or {}) do
        local args = {}
        for k, v in pairs(p) do args[k] = v end
        -- idle comes back keyed idle2..idle9, the same keys startPackage reads.
        args.cancelOther = (i == 1)
        pcall(function() I.AI.startPackage(args) end)
    end
end

local function boostHealth()
    local h = health()
    state.health = state.health or { base = h.base, current = h.current }
    h.base = BOOSTED_HEALTH
    h.current = BOOSTED_HEALTH
end

local function restoreHealth()
    if not state.health then return end
    local h = health()
    h.base = state.health.base
    h.current = math.max(1, math.min(state.health.current, state.health.base))
    state.health = nil
end

-- Reports to the global module that owns this NPC right now.
local function report(event, data)
    core.sendGlobalEvent((state.owner == "meet" and "LMM_" or "LMF_") .. event, data)
end

-- ── essential stand-in ────────────────────────────────────────────────────

pcall(function()
    I.Combat.addOnHitHandler(function(attack)
        if not state.health or not attack or not attack.successful or not attack.damage then return end
        local dmg = attack.damage.health
        if dmg and dmg > 0 then
            local cur = health().current
            if dmg >= cur - 1 then
                attack.damage.health = math.max(0, cur - 1)
            end
        end
    end)
end)

-- ── behaviour ─────────────────────────────────────────────────────────────

local function busyFighting(pkg)
    return pkg and (pkg.type == "Combat" or pkg.type == "Pursue")
end

local function startFollow()
    local p = player()
    if not p then return end
    state.changedAI = true
    pcall(function() I.AI.startPackage({ type = "Follow", target = p, cancelOther = true }) end)
end

local function startWait()
    state.changedAI = true
    pcall(function() I.AI.startPackage({ type = "Wander", distance = 0, cancelOther = true }) end)
end

-- Is there a complete walkable route from here to dest?
local function reachable(dest)
    local ok, status = pcall(function()
        return nearby.findPath(self.position, dest, { agentBounds = types.Actor.getPathfindingAgentBounds(self) })
    end)
    if not ok then return true end   -- can't tell; let the stuck check sort it out
    return status == nearby.FIND_PATH_STATUS.Success
end

-- Indoors: the nearest door out (vanishing through it looks natural).
local function exitDoor(skip)
    local best, bestDist, bestReachable = nil, math.huge, false
    pcall(function()
        for _, d in ipairs(nearby.doors) do
            if lmWorld.teleportDoor(d) and not (skip and skip[d.id]) then
                local dist = (d.position - self.position):length()
                local ok = reachable(d.position)
                if (ok and not bestReachable) or (ok == bestReachable and dist < bestDist) then
                    best, bestDist, bestReachable = d, dist, ok
                end
            end
        end
    end)
    return best
end

local function rotateZ(v, angle)
    local c, s = math.cos(angle), math.sin(angle)
    return util.vector3(v.x * c - v.y * s, v.x * s + v.y * c, 0)
end

-- Outdoors: a reachable point away from the player; later attempts fan out wider.
local function awayPoint(attempt)
    local p = player()
    local away = p and (self.position - p.position) or util.vector3(1, 0, 0)
    away = util.vector3(away.x, away.y, 0)
    if away:length() < 1 then away = util.vector3(1, 0, 0) end
    away = away:normalize()
    local angles = { 0, 0.6, -0.6, 1.2, -1.2, 1.8, -1.8, math.pi }
    local myDist = p and (self.position - p.position):length() or 0
    local fallback = nil
    for i = 1, #angles do
        local a = angles[((i - 1 + (attempt or 0) * 2) % #angles) + 1]
        local target = self.position + rotateZ(away, a) * WALK_AWAY_DIST
        local point = nil
        pcall(function() point = nearby.findNearestNavMeshPosition(target) end)
        point = point or target
        fallback = fallback or point
        local fartherFromPlayer = not p or (point - p.position):length() > myDist
        if fartherFromPlayer and reachable(point) then return point end
    end
    return fallback
end

local function walkTo(dest)
    state.walkTarget = dest
    state.lastPos = self.position
    state.stillFor = 0
    if dest then
        state.changedAI = true
        pcall(function() I.AI.startPackage({ type = "Travel", destPosition = dest, cancelOther = true }) end)
    end
end

local function startWalkAway()
    state.walkingHome, state.walkToDoor, state.attempts, state.triedDoors = false, false, 0, {}
    state.walkStarted = core.getGameTime()
    state.walkKey = lmWorld.key(self.cell)
    if state.purpose ~= "depart" and state.home and atPlace(self.cell, state.home)
        and state.home.position and (state.home.position - self.position):length() < WALK_HOME_DIST
        and reachable(state.home.position) then
        state.walkingHome = true
        walkTo(state.home.position)
        return
    end
    local door = nil
    pcall(function() if not self.cell.isExterior then door = exitDoor() end end)
    if door then
        state.walkToDoor = true
        state.triedDoors[door.id] = true
        walkTo(door.position)
    else
        walkTo(awayPoint(0))
    end
end

-- Walking but not getting anywhere (a wall, a corner): try somewhere else, then give up and stand.
local function unstick()
    state.attempts = (state.attempts or 0) + 1
    state.stillFor = 0
    if state.attempts > 3 then
        state.walkTarget = nil
        pcall(function() I.AI.startPackage({ type = "Wander", distance = 0, cancelOther = true }) end)
        return
    end
    if state.walkToDoor then
        local door = exitDoor(state.triedDoors)
        if door then
            state.triedDoors[door.id] = true
            walkTo(door.position)
            return
        end
        state.walkToDoor = false
    end
    state.walkingHome = false
    walkTo(awayPoint(state.attempts))
end

-- Which way an object faces, in the engine's own convention (yaw formula as a fallback).
local function forwardOf(obj)
    local f = nil
    pcall(function() f = obj.rotation * util.vector3(0, 1, 0) end)
    if not f then
        local yaw = obj.rotation:getYaw()
        f = util.vector3(math.sin(yaw), math.cos(yaw), 0)
    end
    return util.vector3(f.x, f.y, 0):normalize()
end

-- Can the player see us? Out of view = another cell, far away, behind them, or behind a wall.
local function outOfView()
    local p = player()
    if not p or not samePlace(p.cell, self.cell) then return true end
    local toMe = self.position - p.position
    local dist = toMe:length()
    if dist > HIDE_FAR_DIST then return true end
    if dist < HIDE_MIN_DIST then return false end
    local facing = forwardOf(p)
    local flat = util.vector3(toMe.x, toMe.y, 0)
    if flat:length() > 0 and facing:dot(flat:normalize()) < VIEW_COS then return true end
    local blocked = false
    pcall(function()
        local hit = nearby.castRay(p.position + util.vector3(0, 0, 110), self.position + util.vector3(0, 0, 90),
                                   { ignore = p })
        blocked = hit.hit and hit.hitObject ~= self.object
    end)
    return blocked
end

local function keep()
    local pkg = nil
    pcall(function() pkg = I.AI.getActivePackage() end)
    if state.mode == "follow" then
        if busyFighting(pkg) then return end
        local p = player()
        if not (pkg and pkg.type == "Follow" and p and pkg.target == p) then startFollow() end
    elseif state.mode == "wait" then
        if busyFighting(pkg) then return end
        if not (pkg and pkg.type == "Wander") then startWait() end
    elseif state.mode == "meet" then
        if not state.health then boostHealth() end
        if busyFighting(pkg) then return end
        local spot = state.spot
        local away = spot and atPlace(self.cell, spot)
            and (spot.position - self.position):length() > 250
        if away then
            -- Placed nearby out of sight, or pushed off the spot by a fight: walk (back) to it.
            if not (pkg and pkg.type == "Travel") then walkTo(spot.position) end
        elseif not (pkg and pkg.type == "Wander") then
            startWait()
        end
    elseif state.mode == "returning" and not state.reported then
        -- Moved while walking off (sent home because the player left): the old direction means
        -- nothing here, so start again from this spot, which is usually home already.
        local key = lmWorld.key(self.cell)
        if state.walkKey and (key ~= state.walkKey or (state.lastPos and (self.position - state.lastPos):length() > 3000)) then
            startWalkAway()
            return
        end
        if state.walkingHome and state.home and (state.home.position - self.position):length() < 150 then
            state.reported = true
            report("ReadyToGo", { actor = self.object, walkedHome = true })
            return
        end
        -- Reached the door out: leave through it, seen or not.
        if state.walkToDoor and state.walkTarget and (state.walkTarget - self.position):length() < 160 then
            state.reported = true
            report("ReadyToGo", { actor = self.object, walkedHome = false })
            return
        end
        if state.walkTarget then
            local moved = state.lastPos and (self.position - state.lastPos):length() or 999
            state.lastPos = self.position
            local arrived = (state.walkTarget - self.position):length() < 160
            if moved < 40 and not arrived then
                state.stillFor = (state.stillFor or 0) + 1
                if state.stillFor >= STUCK_SECONDS then unstick() end
            else
                state.stillFor = 0
            end
        end
        if outOfView() then
            state.reported = true
            report("ReadyToGo", { actor = self.object, walkedHome = false })
        end
    end
end

local function setMode(mode, owner, spot)
    if owner then state.owner = owner end
    state.purpose = nil
    if mode == "follow" then
        if not state.health then boostHealth() end
        state.mode = "follow"; state.reported = false; startFollow()
    elseif mode == "wait" then
        if not state.health then boostHealth() end
        state.mode = "wait"; startWait()
    elseif mode == "dismiss" then
        state.mode = "returning"; state.reported = false; startWalkAway()
    elseif mode == "depart" then
        state.purpose = "depart"
        state.mode = "returning"; state.reported = false; startWalkAway()
    elseif mode == "meet" then
        if not state.health then boostHealth() end
        state.mode = "meet"; state.reported = false
        state.spot = spot or state.spot
        startWait()
    elseif mode == "appointment" then
        -- Waiting for the meeting time: leave the NPC's own routine alone.
        if state.changedAI then restorePackages(); state.changedAI = false end
        restoreHealth()
        state.mode = "appointment"; state.reported = false
    end
end

return {
    engineHandlers = {
        onInit = function(data)
            data = data or {}
            state.home = data.home
            state.packages = snapshotPackages()
            setMode(data.mode or "follow", data.owner or "follow", data.spot)
        end,
        onUpdate = function(dt)
            local h = health()
            if state.health and h.current < HEALTH_FLOOR then h.current = h.base end
            timer = timer + (dt or 0)
            if timer < KEEPER_INTERVAL then return end
            timer = 0
            keep()
        end,
        onSave = function() return state end,
        onLoad = function(data)
            if type(data) == "table" then
                for k, v in pairs(data) do state[k] = v end
            end
        end,
    },
    eventHandlers = {
        LMF_SetMode = function(e) setMode(e and e.mode, e and e.owner, e and e.spot) end,
        -- Before the global script sends us home: restore health and the original routine.
        LMF_Restore = function()
            restoreHealth()
            -- Followers always changed their packages (saves from before 1.3.0-dev lack the flag).
            if state.changedAI or state.owner ~= "meet" then restorePackages() end
            state.changedAI = false
            state.mode = nil
            report("Restored", { actor = self.object })
        end,
    },
}
