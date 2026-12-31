-- Living Morrowind: chat changes an NPC's real disposition (global script part).
--
-- The daemon judges what the player said (disposition.py) and sends points; this applies them to
-- the NPC's base disposition, the value Admire and Bribe change, which is kept in the save.
--   * Per NPC, at most `daily` points can be won within 24 game hours. Losses have no limit.
--   * Gains shrink as the disposition nears 100.
--
-- Vanilla persuasion in the same conversation needs care. OpenMW keeps its own books while the
-- dialogue window is open: a persuasion changes the disposition at once, and Goodbye then sets it to
-- "value at the start + permanent part". When a script changes the disposition in between, OpenMW
-- takes the present value as the new start, so what was won by persuasion before that counts twice.
-- We note each persuasion and take the double part off again after Goodbye.

local world = require('openmw.world')
local types = require('openmw.types')
local core  = require('openmw.core')

local DAY          = 24 * 3600
local DAILY        = 20
local SHRINK_START = 60      -- from here to 100 gains shrink, down to a point at a time

local M = { eventHandlers = {} }

local won  = {}              -- [actor id] = { since = game time, points = n, told = true }
local talk = nil             -- the open conversation, see startTalk

local function player() return world.players[1] end
local function base(actor) return types.NPC.getBaseDisposition(actor, player()) end
local function shown(actor) return types.NPC.getDisposition(actor, player()) end

local function round(x) return x >= 0 and math.floor(x + 0.5) or -math.floor(-x + 0.5) end

local function whole(x) return x >= 0 and math.floor(x) or -math.floor(-x) end    -- like C++'s int()

local function valid(actor)
    local ok, yes = pcall(function() return actor:isValid() and types.NPC.objectIsInstance(actor) and not types.Actor.isDead(actor) end)
    return ok and yes
end

-- known: the disposition as last seen. engine: what OpenMW thinks it is (set by each persuasion).
-- pending: persuasion since OpenMW last took a new start; double: what will count twice at Goodbye;
-- start: OpenMW's last new start; permanent: the lasting part of all persuasion so far.
local function startTalk(actor)
    talk = { actor = actor, known = base(actor), engine = nil, ours = false, pending = 0, double = 0, start = nil, permanent = 0 }
end

-- OpenMW looks for changes made behind its back only at the next persuasion and at Goodbye, and
-- doesn't notice changes that cancelled out (DialogueManager::updateOriginalDisposition).
local function engineLooks()
    if talk.known ~= talk.engine then
        if talk.ours then talk.double = talk.double + talk.pending end
        talk.pending, talk.start, talk.engine = 0, talk.known, talk.known
    end
    talk.ours = false
end

local function talkingTo(actor) return talk ~= nil and talk.actor.id == actor.id end

-- Any line of dialogue from this NPC; persuasion = "admire success" and so on.
function M.eventHandlers.LMD_Response(data)
    local actor = data and data.actor
    if not actor or not valid(actor) then return end
    if not talkingTo(actor) then
        startTalk(actor)
        return
    end
    local now = base(actor)
    if data.persuasion then
        local change = now - talk.known
        engineLooks()
        talk.pending, talk.engine = talk.pending + change, now
        -- The lasting part, as in MechanicsManager::getPersuasionDispositionChange.
        local mult = tonumber(core.getGMST('fPerTempMult')) or 1
        if mult == 0 then mult = 1 end
        local lasting = whole(change / mult)
        if data.persuasion == "intimidate success" then lasting = -lasting end
        if change > 0 and lasting > 0 and talk.start + talk.permanent + lasting < 0 then lasting = -(talk.start + talk.permanent) end
        talk.permanent = talk.permanent + lasting
    end
    talk.known = now
end

-- After Goodbye.
function M.eventHandlers.LMD_Closed()
    local t = talk
    if t then engineLooks() end
    talk = nil
    if not t or t.double == 0 or not valid(t.actor) then return end
    local ok, err = pcall(function()
        local now = base(t.actor)
        -- The window closed without a Goodbye (a fight): nothing was added.
        if now == t.known and t.start + t.permanent ~= now then return end
        local right, level = now - t.double, shown(t.actor)
        -- OpenMW keeps the disposition between 0 and 100. What it cut off there has to be taken
        -- off the sum before the cut, or too much would go.
        local free = t.start + t.permanent
        if t.double > 0 and level >= 100 then right = math.min(now, math.max(now, free) - t.double)
        elseif t.double < 0 and level <= 0 then right = math.max(now, math.min(now, free) - t.double) end
        if right ~= now then
            types.NPC.setBaseDisposition(t.actor, player(), right)
            print(string.format("[LIVINGMW_DISPO] %s: persuasion counted once (base %d -> %d)", t.actor.recordId, now, right))
        end
    end)
    if not ok then print("[LIVINGMW_DISPO ERROR] " .. tostring(err)) end
end

-- { actor, points, daily }: from the chat, after the NPC's reply.
function M.eventHandlers.LMD_Change(data)
    local actor, want = data and data.actor, tonumber(data and data.points) or 0
    local p = player()
    if not actor or not p or want == 0 or not valid(actor) then return end
    local ok, err = pcall(function()
        local before, now = shown(actor), core.getGameTime()
        local w = won[actor.id]
        if not w or now - w.since >= DAY or now < w.since then w = { since = now, points = 0 } end
        local change, limited = want, false
        if want > 0 then
            local left = math.max(0, (tonumber(data.daily) or DAILY) - w.points)
            change = math.max(1, round(want * math.min(1, (100 - before) / (100 - SHRINK_START))))
            limited = left < change and before < 100
            change = math.min(change, left, 100 - before)
        else
            change = math.max(want, -before)
        end
        if change ~= 0 then
            local value = base(actor)
            types.NPC.setBaseDisposition(actor, p, value + change)
            if change > 0 then
                w.points = w.points + change
                won[actor.id] = w
            end
            if talkingTo(actor) then
                talk.known, talk.ours = value + change, true
            end
        end
        local tell = limited and change == 0 and not w.told
        if limited then w.told = true; won[actor.id] = w end
        local name = types.NPC.record(actor).name
        print(string.format("[LIVINGMW_DISPO] %s: %+d asked, %+d applied, %d -> %d", actor.recordId, want, change, before, shown(actor)))
        if change ~= 0 or tell then
            p:sendEvent("LMD_Changed", { actor = actor, name = name, change = shown(actor) - before,
                                         gained = math.max(0, change), limited = tell or nil })
        end
    end)
    if not ok then print("[LIVINGMW_DISPO ERROR] " .. tostring(err)) end
end

function M.onSave()
    local keep, now = {}, core.getGameTime()
    for id, w in pairs(won) do
        if now - w.since < DAY then keep[id] = w end
    end
    return { won = keep }
end

function M.onLoad(data)
    won, talk = (data and data.won) or {}, nil
end

return M
