-- Living Morrowind: follower system, global side (used by sent_global.lua)
--
-- An NPC who agrees in chat to travel with the player gets lm_follower.lua
-- attached. This module keeps the list of followers and their homes, brings
-- followers along if they are left behind (Recall, Intervention, another mod
-- disabling or moving them), and sends dismissed followers home: once the
-- follower reports it is out of the player's view, it restores its own health
-- and routine, is teleported home, and the script is removed again.

local world = require('openmw.world')
local types = require('openmw.types')
local util  = require('openmw.util')
local lmWorld = require('scripts.living_morrowind.lm_world')

local FOLLOWER_SCRIPT = "scripts/living_morrowind/lm_follower.lua"
local maxFollowers    = 3       -- FOLLOWER_MAX in .env; the daemon sends it with each command
local CHECK_INTERVAL  = 1.0
local LEFT_BEHIND_SEC = 3       -- seconds apart from the player before catching up
local FAR_EXTERIOR    = 6000    -- in exteriors, farther than this counts as left behind
local FAR_WALLED      = 1200    -- ...and this with a wall of the Imperial City in between

local M = {}

-- followers[actor.id] = { actor, name, mode, home = { cellName, isExterior, position, rotation }, apart }
local followers = {}
local timer = 0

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

local function count()
    local n = 0
    for _ in pairs(followers) do n = n + 1 end
    return n
end

local function pushState()
    local p = getPlayer()
    if not p then return end
    local states = {}
    for id, f in pairs(followers) do states[id] = f.mode end
    p:sendEvent("LMF_State", { followers = states, count = count(), max = maxFollowers })
end

-- Who may be recruited: living NPCs, within the party limit. Whether an NPC's duties
-- (quests, training, scripts of their own) keep them here is decided by the daemon,
-- which only sends "follow" for NPCs who may leave.
local function whyNot(actor)
    if not actor or not actor:isValid() then return "is gone" end
    if actor.type ~= types.NPC then return "can't travel with you" end
    if types.Actor.isDead(actor) then return "is dead" end
    if count() >= maxFollowers then return "won't join so large a group" end
    return nil
end

local function homeOf(actor)
    return lmWorld.ref(actor.cell, actor.position, actor.rotation:getYaw())   -- a plain number saves cleanly
end

-- Set by sent_global.lua: an NPC with a meet-up who joins the player keeps the home
-- they had before the meeting (sent_meetups.takeOver); nil if there was no meeting.
M.homeBeforeMeeting = function(actor) return nil end

local function recruit(actor)
    local reason = whyNot(actor)
    if reason then
        notify(nameOf(actor) .. " " .. reason .. ".")
        print("[LIVINGMW_FOLLOW] Not recruiting " .. tostring(actor and actor.recordId) .. ": " .. reason)
        return
    end
    local home = M.homeBeforeMeeting(actor) or homeOf(actor)
    followers[actor.id] = { actor = actor, name = nameOf(actor), mode = "follow", home = home, apart = 0 }
    if actor:hasScript(FOLLOWER_SCRIPT) then
        actor:sendEvent("LMF_SetMode", { mode = "follow", owner = "follow" })
    else
        actor:addScript(FOLLOWER_SCRIPT, { mode = "follow", owner = "follow", home = home })
    end
    notify(followers[actor.id].name .. " is now travelling with you.")
    print("[LIVINGMW_FOLLOW] Recruited " .. actor.recordId)
    pushState()
end

local function setMode(actor, mode)
    local f = actor and followers[actor.id]
    if not f then return false end
    f.mode = (mode == "dismiss") and "returning" or mode
    actor:sendEvent("LMF_SetMode", { mode = mode })
    if mode == "wait" then notify(f.name .. " will wait here.")
    elseif mode == "follow" then notify(f.name .. " is following you again.")
    elseif mode == "dismiss" then notify(f.name .. " heads for home.") end
    pushState()
    return true
end

local function forget(actor, why)
    if actor then followers[actor.id] = nil end
    pcall(function()
        if actor and actor:isValid() and actor:hasScript(FOLLOWER_SCRIPT) then actor:removeScript(FOLLOWER_SCRIPT) end
    end)
    print("[LIVINGMW_FOLLOW] " .. tostring(actor and actor.recordId) .. " " .. (why or "released"))
    pushState()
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

-- Behind the player, a short step away, on the same floor.
local function sendHome(actor, home)
    pcall(function()
        local cell = lmWorld.cellOf(world, home)
        if cell then actor:teleport(cell, home.position, { rotation = util.transform.rotateZ(home.yaw or 0) }) end
    end)
end

local function besidePlayer(p)
    return p.position - forwardOf(p) * 120
end

local function apart(actor, p)
    local ac, pc = actor.cell, p.cell
    if not ac or not pc then return true end
    if not lmWorld.sameSpace(ac, pc) then return true end
    if not ac.isExterior then return false end
    local dist = (actor.position - p.position):length()
    return dist > FAR_EXTERIOR or (dist > FAR_WALLED and lmWorld.walledOff(actor, p))
end

local function keep(dt)
    timer = timer + dt
    if timer < CHECK_INTERVAL then return end
    local step = timer
    timer = 0
    local p = getPlayer()
    if not p then return end
    for id, f in pairs(followers) do
        local a = f.actor
        if not a or not a:isValid() then
            forget(a, "is no longer valid; dropped from followers")
        elseif types.Actor.isDead(a) then
            notify(f.name .. " has died.")
            forget(a, "died while following")
        elseif f.mode == "follow" then
            -- Another mod may have disabled them (schedules send NPCs indoors at night).
            local disabled = (a.enabled == false)
            if disabled or apart(a, p) then
                f.apart = (f.apart or 0) + step
                if disabled or f.apart >= LEFT_BEHIND_SEC then
                    f.apart = 0
                    pcall(function()
                        a:teleport(p.cell, besidePlayer(p), { onGround = true })   -- the cell itself: also names its world
                    end)
                    a:sendEvent("LMF_SetMode", { mode = "follow" })
                end
            else
                f.apart = 0
            end
        elseif f.mode == "returning" and not f.sentHome and apart(a, p) then
            -- The player left (Recall, a door) before the follower walked out of view.
            -- Its script stops when its cell unloads, so send it home now; it restores
            -- itself and reports in once its home cell is next loaded.
            f.apart = (f.apart or 0) + step
            if f.apart >= LEFT_BEHIND_SEC and f.home then
                f.sentHome = true
                sendHome(a, f.home)
            end
        end
    end
end

-- ── public interface ──────────────────────────────────────────────────────

M.eventHandlers = {
    -- From the player's chat: { actor, action = "follow" | "wait" | "dismiss" }
    LMF_Command = function(e)
        local actor, action = e and e.actor, e and e.action
        if not actor then return end
        if tonumber(e.max) then maxFollowers = math.max(1, math.min(10, tonumber(e.max))) end
        if action == "follow" then
            if followers[actor.id] then setMode(actor, "follow") else recruit(actor) end
        elseif action == "wait" or action == "dismiss" then
            if not setMode(actor, action) then
                print("[LIVINGMW_FOLLOW] Ignored '" .. tostring(action) .. "' for non-follower " .. tostring(actor.recordId))
            end
        end
    end,
    -- The follower walked out of view (or reached home): restore it, then send it home.
    LMF_ReadyToGo = function(e)
        local f = e and e.actor and followers[e.actor.id]
        if not f then return end
        f.walkedHome = e.walkedHome
        e.actor:sendEvent("LMF_Restore", {})
    end,
    LMF_Restored = function(e)
        local actor = e and e.actor
        local f = actor and followers[actor.id]
        if not f then return end
        if not f.walkedHome and f.home then
            pcall(function()
                sendHome(actor, f.home)
            end)
        end
        forget(actor, "returned home")
    end,
}

function M.onUpdate(dt)
    pcall(keep, dt or 0)
end

function M.onSave()
    local list = {}
    for id, f in pairs(followers) do
        list[#list + 1] = { actor = f.actor, name = f.name, mode = f.mode, home = f.home, sentHome = f.sentHome }
    end
    return { followers = list }
end

function M.onLoad(data)
    followers = {}
    for _, f in ipairs((data and data.followers) or {}) do
        if f.actor and f.actor:isValid() then
            followers[f.actor.id] = { actor = f.actor, name = f.name, mode = f.mode, home = f.home,
                                      sentHome = f.sentHome, apart = 0 }
        end
    end
    pushState()
end

-- For the player script after a load or a new game.
function M.pushState() pushState() end

function M.isFollower(actor) return actor ~= nil and followers[actor.id] ~= nil end

-- A follower sent on ahead to a meeting (sent_meetups.lua) leaves the party for now; their
-- script stays (the meet-up module takes it over). Returns their home.
function M.release(actor)
    local f = actor and followers[actor.id]
    if not f then return nil end
    followers[actor.id] = nil
    print("[LIVINGMW_FOLLOW] " .. actor.recordId .. " goes on ahead to a meeting")
    pushState()
    return f.home
end

return M
