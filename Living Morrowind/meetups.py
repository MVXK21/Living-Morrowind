"""Living Morrowind: meet-ups.

The player asks an NPC in chat to meet them somewhere at a certain time. The NPC
agrees with a tag, [MEET: place | day | hour]. This module reads the tag, turns
the place into something the game can find (a town, a building, a wilderness site
or the player's own spot) and the day and hour into a game time, and writes the
prompt lines that tell the NPC about its appointment. The game side lives in
scripts/living_morrowind/sent_meetups.lua (global) and lm_follower.lua (on the NPC).

Places come from the landmass map the daemon builds from the load order:
  * a town (an exterior cell name, such as Balmora): the NPC waits in its centre;
  * a building in a town ("Balmora, Eight Plates"): just inside its entrance;
  * any other named interior (a cave, fort, shrine, tomb, mine): outside its entrance;
  * "here": the spot where the player stood when they asked.
"""

import math
import re

import cyrodiil_world
import landmass

DAY = 86400
HOUR = 3600
WAIT_HOURS_DEFAULT = 3
MAX_DAYS_AHEAD = 30
OUTCOME_DAYS = 3          # how long the NPC dwells on a missed meeting

# ── calendar (same arithmetic as OpenMW's openmw_aux/calendar.lua) ─────────────

_MONTHS = ["Morning Star", "Sun's Dawn", "First Seed", "Rain's Hand", "Second Seed", "Midyear",
           "Sun's Height", "Last Seed", "Hearthfire", "Frostfall", "Sun's Dusk", "Evening Star"]
_MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
_WEEKDAYS = ["Sundas", "Morndas", "Tirdas", "Middas", "Turdas", "Fredas", "Loredas"]
_STARTING_YEAR, _STARTING_YEAR_DAY, _STARTING_WEEKDAY = 427, 227, 5


def calendar(ts):
    """Game time in seconds -> dict(year, month name, day, weekday, hour, minute)."""
    ts = max(0.0, float(ts or 0))
    day = int(ts // DAY) + _STARTING_YEAR_DAY - 1
    year = day // 365 + _STARTING_YEAR
    yday = day % 365 + 1
    wday = (day + _STARTING_WEEKDAY - _STARTING_YEAR_DAY) % 7
    month = 0
    while yday > _MONTH_DAYS[month]:
        yday -= _MONTH_DAYS[month]
        month += 1
    rest = ts % DAY
    return {"year": year, "month": _MONTHS[month], "day": yday, "weekday": _WEEKDAYS[wday],
            "hour": int(rest // HOUR), "minute": int(rest % HOUR // 60)}


def part_of_day(hour):
    if hour < 5:
        return "the dead of night"
    if hour < 8:
        return "early morning"
    if hour < 12:
        return "morning"
    if hour < 14:
        return "midday"
    if hour < 18:
        return "afternoon"
    if hour < 21:
        return "evening"
    return "night"


def date_text(ts, with_year=True):
    c = calendar(ts)
    year = f", 3E {c['year']}" if with_year else ""
    return f"{c['weekday']}, {c['day']} {c['month']}{year}"


def time_text(ts):
    c = calendar(ts)
    return f"{c['hour']:02d}:{c['minute']:02d}"


def now_line(game_time):
    """'### Date and Time' prompt lines, or [] if the game did not send the time."""
    if game_time is None:
        return []
    c = calendar(game_time)
    return ["### Date and Time",
            f"- It is {date_text(game_time)}, {time_text(game_time)} ({part_of_day(c['hour'])}).", ""]


def when_text(ts, now):
    """'today at 18:00', 'tomorrow at 09:00' or 'on Fredas, 18 Last Seed at 12:00'."""
    days = int(ts // DAY) - int(now // DAY)
    at = f"at {time_text(ts)}"
    if days == 0:
        return f"today {at}"
    if days == 1:
        return f"tomorrow {at}"
    if days == -1:
        return f"yesterday {at}"
    return f"on {date_text(ts, with_year=False)} {at}"


# ── the tag ──────────────────────────────────────────────────────────────────

_MEET_TAG = re.compile(r"\[\s*MEET\s*:\s*([^\]]*)\]", re.IGNORECASE)
_CANCEL_TAG = re.compile(r"\[\s*CANCEL[_ ]MEET(?:ING)?\s*\]", re.IGNORECASE)

_HOUR_WORDS = {"midnight": 0, "dawn": 6, "sunrise": 6, "morning": 8, "noon": 12, "midday": 12,
               "afternoon": 14, "dusk": 19, "sunset": 19, "evening": 19, "night": 21, "nightfall": 21}
_DAY_WORDS = {"today": 0, "tonight": 0, "now": 0, "tomorrow": 1, "day after tomorrow": 2}


def parse_day(text):
    s = str(text or "").strip().lower()
    if not s:
        return 0
    if s in _DAY_WORDS:
        return _DAY_WORDS[s]
    m = re.search(r"-?\d+", s)
    if m:
        return int(m.group(0))
    for word, n in (("one", 1), ("two", 2), ("three", 3), ("four", 4), ("five", 5), ("six", 6), ("seven", 7)):
        if re.search(rf"\b{word}\b", s):
            return n
    return None


def parse_hour(text):
    """Hour as a float (18.5 for 18:30), or None."""
    s = str(text or "").strip().lower()
    if not s:
        return None
    for word, h in _HOUR_WORDS.items():
        if s == word:
            return float(h)
    m = re.match(r"^(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)?", s)
    if not m:
        for word, h in _HOUR_WORDS.items():
            if word in s:
                return float(h)
        return None
    h, mins, ampm = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").replace(".", "")
    if ampm == "pm" and h < 12:
        h += 12
    elif ampm == "am" and h == 12:
        h = 0
    if h > 24 or mins > 59:
        return None
    return (h % 24) + mins / 60.0


def meeting_time(now, day, hour):
    """Game time of the meeting. 'Today' at an hour already past means tomorrow."""
    day = max(0, min(MAX_DAYS_AHEAD, int(day)))
    target = (int(now // DAY) + day) * DAY + hour * HOUR
    if target < now - 15 * 60:
        target += DAY
    return target


def take_tags(reply):
    """Remove [MEET: ...] / [CANCEL_MEET] from a reply.
    Returns (reply, ("meet", place, day, hour) | ("cancel",) | None)."""
    if not reply:
        return reply, None
    found = None
    for m in _MEET_TAG.finditer(reply):
        parts = [p.strip() for p in m.group(1).split("|")]
        place = parts[0] if parts else ""
        day = parts[1] if len(parts) > 2 else (parts[1] if len(parts) == 2 and parse_hour(parts[1]) is None else "0")
        hour = parts[2] if len(parts) > 2 else (parts[1] if len(parts) == 2 else "")
        found = ("meet", place, day, hour)
    if _CANCEL_TAG.search(reply) and not found:
        found = ("cancel",)
    reply = _CANCEL_TAG.sub("", _MEET_TAG.sub("", reply))
    reply = re.sub(r"[ \t]{2,}", " ", reply).strip()
    return reply, found


# ── places ───────────────────────────────────────────────────────────────────

_HERE = {"here", "right here", "this spot", "this place", "this very spot", "where we are",
         "where we stand", "where i am", "where we are now", "here and now"}
_STOP = {"the", "of", "a", "an", "at", "in", "on", "to", "by", "near", "outside", "inside",
         "front", "my", "your", "our", "old", "place", "entrance", "door", "gate"}
_index_cache = {"key": None}


def _tokens(text):
    s = str(text or "").lower().replace("\u2019", "'")
    s = re.sub(r"'s\b", "", s).replace("'", "")
    words = re.split(r"[^a-z0-9\-]+", s)
    out = []
    for w in words:
        for part in w.split("-") if "-" in w and len(w) > 12 else [w]:
            if not part or part in _STOP:
                continue
            if len(part) > 3 and part.endswith("s") and not part.endswith("ss"):
                part = part[:-1]
            out.append(part)
    return out


def _index():
    """Towns (exterior cell names -> grid cells) and interiors, tokenised once per map."""
    data = landmass.load_map() or {}
    key = (id(data), len(data.get("interiors") or {}), len(data.get("grid") or {}))
    if _index_cache["key"] == key:
        return _index_cache
    towns = {}
    for gkey, entry in (data.get("grid") or {}).items():
        try:
            name = entry[2]
            gx, gy = (int(v) for v in gkey.split(","))
        except Exception:
            continue
        if name:
            towns.setdefault(name.lower(), {"name": name, "cells": []})["cells"].append((gx, gy))
    interiors = sorted((data.get("interiors") or {}).keys())
    cands = [(n, "town", set(_tokens(n))) for n in towns] + [(n, "interior", set(_tokens(n))) for n in interiors]
    _index_cache.update(key=key, towns=towns, interiors=set(interiors), interior_list=interiors, cands=cands)
    return _index_cache


def _town_centre(cells):
    cx = sum(c[0] for c in cells) / len(cells)
    cy = sum(c[1] for c in cells) / len(cells)
    return min(cells, key=lambda c: ((c[0] - cx) ** 2 + (c[1] - cy) ** 2, c))


def _titled(name):
    return " ".join(w[:1].upper() + w[1:] for w in name.split(" "))


def _for_town(idx, name):
    t = idx["towns"][name]
    gx, gy = _town_centre(t["cells"])
    return {"kind": "town", "label": t["name"], "gx": gx, "gy": gy, "cells": []}


def _for_interior(idx, name):
    prefix = name.split(",")[0].strip()
    if "," in name and prefix in idx["towns"]:
        return {"kind": "inside", "label": _titled(name), "cells": [name]}
    # A wilderness site: wait outside. The game picks the first of these cells with a door outdoors.
    group = [n for n in idx["interior_list"] if n == prefix or n.startswith(prefix + ",")]
    group.sort(key=lambda n: (n != name, n != prefix, len(n), n))
    return {"kind": "outside", "label": _titled(prefix), "cells": group[:8]}


def resolve_place(text, context_town="", world=""):
    """A meeting place from the AI's words: dict(kind, label, cells, gx, gy) or None.
    world: "cyrodiil" when the player is in the Cyrodiil mod's land; its places then come first."""
    q = str(text or "").strip().lower().strip(".!?\"'")
    if q not in _HERE and cyrodiil_world.installed():
        def cyr():
            return cyrodiil_world.find_place(text, context_town if world == "cyrodiil" else "", _tokens)
        if world == "cyrodiil":
            return cyr() or _resolve_classic(text, "")
        # Other mods may have an empty field already called Bruma; the built city is meant.
        name = cyrodiil_world.clean_name(q).lower()
        if cyrodiil_world.is_city(q) and not any(n.startswith(name + ",") for n in _index()["interior_list"]):
            return cyr()
        return _resolve_classic(text, context_town) or cyr()
    return _resolve_classic(text, context_town)


def _resolve_classic(text, context_town=""):
    """resolve_place for places in Morrowind's own format."""
    q = re.sub(r"\s+", " ", str(text or "").strip().lower().strip(".!?\"'"))
    q = re.sub(r"^(the|at the|at)\s+", "", q)
    if not q:
        return None
    if q in _HERE or re.fullmatch(r"(right )?(here|this spot)( again)?", q):
        return {"kind": "here", "label": "here", "cells": []}
    idx = _index()
    ctx = str(context_town or "").strip().lower()
    if q in idx["interiors"]:
        return _for_interior(idx, q)
    if q in idx["towns"]:
        return _for_town(idx, q)
    if ctx and f"{ctx}, {q}" in idx["interiors"]:
        return _for_interior(idx, f"{ctx}, {q}")
    qt = _tokens(q)
    if not qt:
        return None
    best = None
    for name, kind, ct in idx["cands"]:
        if not all(t in ct or (len(t) >= 5 and any(c.startswith(t) for c in ct)) for t in qt):
            continue
        in_ctx = bool(ctx) and (name == ctx or name.startswith(ctx + ","))
        score = (0 if in_ctx else 1, len(ct) - len(qt), 0 if kind == "town" else 1, len(name), name)
        if best is None or score < best[0]:
            best = (score, name, kind)
    if not best:
        return None
    _, name, kind = best
    return _for_town(idx, name) if kind == "town" else _for_interior(idx, name)


# Private rooms and back rooms: rarely meeting places, and they swamp the list (Narsis has dozens).
_PRIVATE = re.compile(r"\b(house|home|residence|manor|farmhouse|estate|apartment|apartments|storeroom|storage|basement|cellar|room|rooms|quarters|"
                      r"shack|hut|vault|cell|cells|attic|loft|sewers?|underworks|bedroom|office|offices|"
                      r"warehouse|stable|stables|tower top|upper level|lower level)\b|:", re.IGNORECASE)


# The Cyrodiil mod names every tower, dungeon and private wing of a castle.
_CYR_BACK = re.compile(r"\b(tower|barracks|dungeon|undercroft|living|service hall|secret|lords manor|for sale|captain|"
                       r"private|hidden|sanctum|deck|cabin|ii|upstairs|second floor|third floor|wing|prison|bastion|lobby|bloodworks|tunnel|"
                       r"old way|catacombs|subterrane|chambers|lodgings?|study|mausoleum|watchtower|armory|archives|scrolls|crypt|2nd floor|3rd floor)\b", re.IGNORECASE)


def town_places(town, limit=60, world=""):
    """Public buildings in a town, for the prompt: 'Eight Plates', 'Guild of Mages', ..."""
    town = str(town or "").strip().lower()
    if not town:
        return []
    if world == "cyrodiil":
        return [n for n in cyrodiil_world.rooms_in(town) if not _PRIVATE.search(n) and not _CYR_BACK.search(n)][:limit]
    names = []
    for n in _index()["interior_list"]:
        if n.startswith(town + ", "):
            rest = n[len(town) + 2:]
            if "," not in rest and not _PRIVATE.search(rest):
                names.append(_titled(rest))
    return names[:limit]


_MEET_WORDS = re.compile(r"\b(meet|meeting|rendezvous|see you at|find me at|wait for me at|join me at|"
                         r"come to|come by|appointment)\b", re.IGNORECASE)


def mentions_meeting(text):
    return bool(_MEET_WORDS.search(str(text or "")))


def spec(place, time, until):
    """The response field the game reads (sent_ipc.extractMeetup)."""
    def clean(s):
        return re.sub(r'["\\|;\n\r]', "", str(s or ""))
    return "|".join(["meet", place["kind"], str(int(time)), str(int(until)),
                     str(place.get("gx", "")), str(place.get("gy", "")), clean(place["label"]),
                     ";".join(clean(c) for c in place.get("cells") or [])])


# ── prompt rules ─────────────────────────────────────────────────────────────

def rules(t, game_time, player_line, context_town, block_reason, wait_hours, world=""):
    """Prompt lines about meeting the player, and the meet-up actions this NPC may take.
    t: the NPC's data from the game (t['meetup'], t['meetup_outcome'] from sent_meetups.lua).
    block_reason: why this NPC can't go anywhere with the player (None if it can).
    Returns (lines, allowed) with allowed a subset of {'meet', 'cancel', 'leave'}."""
    t = t if isinstance(t, dict) else {}
    meet = t.get("meetup") if isinstance(t.get("meetup"), dict) else None
    outcome = t.get("meetup_outcome") if isinstance(t.get("meetup_outcome"), dict) else None
    now = game_time
    lines = ["### Meeting The Player"]
    allowed = set()
    how = ("add the tag [MEET: place | day | hour] to your reply. place: the place's name as the player "
           "or you named it (a town, a building such as 'Balmora, Eight Plates', a fort, cave, shrine or "
           "other named place), or 'here' for this very spot; day: 0 for today, 1 for tomorrow, 2 for the "
           "day after, and so on; hour: 0 to 23")
    if t.get("follower_state") == "returning":
        return [], set()
    follower = t.get("follower_state") in ("follow", "wait")
    phase = meet and meet.get("phase")
    place = (meet or {}).get("place") or "the agreed place"
    when = ""
    if meet and now is not None and meet.get("time") is not None:
        when = " " + when_text(float(meet["time"]), now)
    if phase in ("waiting", "arriving"):
        lines += [f"- You came to {place} to meet the player, as you had agreed{when}, and here they are.",
                  "- If they say goodbye, release you or part ways with you, agree and add [DISMISS]."]
        allowed = {"leave"}
    elif phase in ("scheduled", "departing"):
        lines += [f"- You agreed to meet the player at {place}{when}.",
                  f"- If they change the place or time, agree and {how}.",
                  "- If they call the meeting off, agree and add [CANCEL_MEET]."]
        allowed = {"meet", "cancel"}
    elif phase == "leaving":
        lines += [f"- You met the player at {place} and are on your way home."]
    elif follower:
        # A companion sent on ahead (Dec 2026: the user recruited, then said "meet me there at 9pm").
        lines.append(f"- If the player asks you to go on ahead, or to meet them somewhere at a certain time, agree "
                     f"and {how}. You leave their side until then and rejoin them when they arrive.")
        allowed = {"meet"}
    elif block_reason:
        lines.append(f"- If the player asks you to meet them somewhere later, decline in character: {block_reason}. "
                     "Never add [MEET].")
    else:
        lines.append(f"- If the player asks you to meet them somewhere at a certain time, you may agree (or suggest "
                     f"another time). When you agree, {how}. You will wait there about {wait_hours} hours.")
        allowed = {"meet"}
    if outcome and not phase and outcome.get("status") == "missed" and now is not None:
        t_out = outcome.get("time")
        if t_out is not None and now - float(t_out) < OUTCOME_DAYS * DAY:
            lines.append(f"- The player did not come to meet you at {outcome.get('place') or 'the agreed place'} "
                         f"{when_text(float(t_out), now)}. You waited for hours, then went home.")
    if "meet" in allowed and mentions_meeting(player_line):
        lines.append("- The player's words are about meeting up. If you agree to a place and time in this reply, "
                     "the [MEET: ...] tag is required: words alone arrange nothing. "
                     "For example: [MEET: Balmora, Eight Plates | 0 | 20].")
        places = town_places(context_town, world=world)
        if places:
            lines.append(f"- Public places in {_titled(context_town)} you might name: {', '.join(places)}.")
    if len(lines) == 1:
        return [], allowed
    lines += ["- These tags are instructions to the game: never mention them or explain them in words.", ""]
    return lines, allowed


def plan(found, allowed, now, context_town, wait_hours, world=""):
    """Turn a tag from take_tags into (response spec, log text) or (None, reason)."""
    if not found:
        return None, None
    if found[0] == "cancel":
        if "cancel" not in allowed:
            return None, "not allowed for this NPC right now"
        return "cancel", "called off"
    if "meet" not in allowed:
        return None, "not allowed for this NPC right now"
    if now is None:
        return None, "the game did not send the time"
    _, place_text, day_text, hour_text = found
    place = resolve_place(place_text, context_town, world)
    if not place:
        return None, f"no place called '{place_text}' found in the load order"
    day, hour = parse_day(day_text), parse_hour(hour_text)
    if hour is None:
        return None, f"could not read the hour '{hour_text}'"
    if day is None:
        day = 0
    at = meeting_time(now, day, hour)
    until = at + wait_hours * HOUR
    return spec(place, at, until), f"{place['label']} {when_text(at, now)}"


# ── safety net: the AI agreed in words but left out the tag ─────────────────
# Seen in the user's game (Dec 2, DeepSeek): "Shumalkashudanit at the eighth bell, then",
# no tag, no meeting. When the player talked about meeting and the NPC may agree, a
# small second call reads the exchange and states the agreement, if there was one.

EXTRACT_SYSTEM = ("You read a short exchange from a role-playing game and report, in a fixed format, whether "
                  "the character agreed to meet the player at a definite place and time. You never role-play.")


def extraction_prompt(exchange, npc_name, game_time):
    """exchange: [(speaker, text), ...], oldest first, ending with the NPC's new reply."""
    talk = "\n".join(f"{who}: {text}" for who, text in exchange if text)
    now = f"{date_text(game_time)}, {time_text(game_time)}" if game_time is not None else "unknown"
    return (f"It is now {now} in the game.\n\nThe exchange:\n{talk}\n\n"
            f"Did {npc_name}, in their LAST reply, agree (or confirm) to meet the player at a definite place and time? "
            "Count it only if both a place and a time are settled somewhere in the exchange.\n"
            "If yes, answer with exactly one line:\nMEET: place | day | hour\n"
            "place = the place's name as spoken; day = 0 for today, 1 for tomorrow, and so on; hour = 0 to 23 "
            "(the eighth bell or 8 in the evening = 20, noon = 12). If not, answer exactly: NONE")


def parse_extraction(text):
    """The answer to extraction_prompt -> ("meet", place, day, hour) or None."""
    m = re.search(r"MEET\s*:\s*([^\n\]]+)", str(text or ""), re.IGNORECASE)
    if not m:
        return None
    _, found = take_tags(f"[MEET: {m.group(1).strip()}]")
    if not found or not found[1] or found[1].strip().upper() == "NONE":
        return None
    return found
