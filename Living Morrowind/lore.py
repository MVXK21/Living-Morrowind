"""
Living Morrowind's scoped lore library (docs/lore-plan.md).

The library is a folder of JSON files (lore/*.json), each holding short lore
entries tagged with who would know them (everyone, a land, the locals of a
place, a faction, a race) and how deep they go (common, specialist,
scholar). Each NPC gets an expertise level per knowledge area from their
skills, class and faction (lore/expertise.json), and each reply gets only the
few entries that fit both the NPC and what is being talked about.

Modelled on Living Cyrodiil's lore library (lore.py, expertise.py).
Knowledge cutoff: nothing after 3E 427; events of 3E 427 are tagged with the
journal stage that makes them known.
"""

import json
import os
import re

import cyrodiil_world

HERE = os.path.dirname(os.path.abspath(__file__))
LORE_DIR = os.path.join(HERE, "lore")
EXPERTISE_FILE = "expertise.json"

MAX_ENTRIES = 4     # matched entries per reply
MAX_ALWAYS = 2      # plus up to this many "always" entries (local summaries)
NONE, SOME, DEEP = 0, 1, 2
DEPTHS = ("common", "specialist", "scholar")
KNOWN_BY_KINDS = ("everyone", "land", "locals", "faction", "race")

CUTOFF_LINE = (
    "It is 3E 427. You know nothing of anything that happens after this year. If your own knowledge "
    "includes later events (an Oblivion Crisis, a Red Year, a Fourth Era, the fall of anyone or anything), "
    "they have not happened and you have never heard of them."
)


# ─── Names ────────────────────────────────────────────────────────────────

def norm(name):
    """Lower case, trimmed, without "Great House"/"House"/"The" in front,
    so "Great House Hlaalu", "House Hlaalu" and "Hlaalu" all match."""
    s = re.sub(r"\s+", " ", str(name or "").replace("&", " and ")).strip().lower()
    for prefix in ("great house ", "house ", "the "):
        if s.startswith(prefix):
            s = s[len(prefix):]
    # Tamriel Data's regional copies of the guilds ("Skyrim Imperial Legion",
    # "Cyrodiil Mages Guild") count as the guild itself.
    for prefix in ("skyrim ", "cyrodiil ", "hammerfell "):
        if s.startswith(prefix) and len(s) > len(prefix) + 3:
            s = s[len(prefix):]
    if s.endswith(" office"):
        s = s[: -len(" office")]
    return s


def faction_text(factions):
    """'Mages Guild (Apprentice), Temple' from the Lua faction list (or plain strings)."""
    labels = []
    if isinstance(factions, str):
        return factions if factions and factions != "None" else ""
    for f in factions or []:
        if isinstance(f, str):
            labels.append(f)
        elif isinstance(f, dict):
            label = f.get("name") or f.get("id") or ""
            if not label:
                continue
            if f.get("rank_name"):
                label += f" ({f['rank_name']})"
            if f.get("expelled"):
                label += " (expelled)"
            labels.append(label)
    return ", ".join(labels)


# ─── The NPC as the library sees them ─────────────────────────────────────

class Profile:
    """Who is speaking: built from the game's target data and the location."""

    def __init__(self, race="", class_name="", factions=None, skills=None, major_skills=None,
                 minor_skills=None, landmass="", places=None, narrator=False, world="", hears=1, close=False):
        self.race = norm(race)
        self.class_name = norm(class_name)
        # {normalised faction name: (rank, expelled)}
        self.factions = {}
        for f in factions or []:
            if isinstance(f, dict):
                name = norm(f.get("name") or f.get("id"))
                if name:
                    self.factions[name] = (int(f.get("rank") or 0), bool(f.get("expelled")))
            elif isinstance(f, str) and f.strip() and f.strip() != "None":
                self.factions[norm(f)] = (0, False)
        self.skills = {str(k).lower(): int(v) for k, v in (skills or {}).items()} if isinstance(skills, dict) else {}
        self.major_skills = {str(s).lower() for s in (major_skills or [])}
        self.minor_skills = {str(s).lower() for s in (minor_skills or [])}
        self.landmass = (landmass or "").lower()
        # Lower-case names of where they are: cell, town, region.
        self.places = [p.lower() for p in (places or []) if p]
        self.narrator = narrator
        # "cyrodiil": at home in the land of the "Cyrodiil for OpenMW" mod (see Entry.world).
        self.world = world or ""
        # News of the Emperor's death (Cyrodiil mod): known from this stage on; close: of the council or a companion.
        self.hears, self.close = hears, close

    def heard(self, quests):
        """The journal stages as this person knows them: without news that hasn't reached them."""
        if not isinstance(quests, dict) or not quests.get(cyrodiil_world.EMPEROR_DEAD):
            return quests
        try:
            if int(quests[cyrodiil_world.EMPEROR_DEAD]) >= self.hears:
                return quests
        except (TypeError, ValueError):
            pass
        return {k: v for k, v in quests.items() if k != cyrodiil_world.EMPEROR_DEAD}

    @classmethod
    def from_target(cls, target, location=None):
        target = target if isinstance(target, dict) else {}
        factions = target.get("factions")
        if not factions and target.get("faction") and target.get("faction") != "None":
            factions = [target.get("faction")]
        landmass, places = _location_parts(location)
        hears = cyrodiil_world.hears_from(target, location)
        if target.get("home"):
            # The game says where they are from: they know that place, not the one they are visiting.
            landmass, places = "cyrodiil", cyrodiil_world.home_places(target, location)
            location = {"world": "cyrodiil"}
        return cls(race=target.get("race", ""), class_name=target.get("class", ""), factions=factions,
                   skills=target.get("skills"), major_skills=target.get("major_skills"),
                   minor_skills=target.get("minor_skills"), landmass=landmass, places=places,
                   hears=hears, close=hears <= 1,
                   world=(location or {}).get("world") if isinstance(location, dict) else "")

    @classmethod
    def for_narrator(cls, location=None):
        landmass, places = _location_parts(location)
        return cls(landmass=landmass, places=places, narrator=True,
                   world=(location or {}).get("world") if isinstance(location, dict) else "")

    def faction_rank(self, name):
        """(member, rank) for a faction, expelled members counting as outsiders."""
        rank, expelled = self.factions.get(norm(name), (None, False))
        if rank is None or expelled:
            return False, 0
        return True, rank


def _location_parts(location):
    if not isinstance(location, dict):
        return "", []
    places = [location.get("cell"), location.get("settlement"), location.get("region")]
    cell = location.get("cell") or ""
    # "Balmora, Council Club" -> also "Balmora"
    if "," in cell:
        places.append(cell.split(",")[0])
    if location.get("side"):
        places.append(location["side"])      # Nibenay or Colovia
    return location.get("landmass") or "", [p for p in places if p]


# ─── Expertise ────────────────────────────────────────────────────────────

class Expertise:
    """Knowledge areas (lore/expertise.json) and each NPC's level in them."""

    def __init__(self, data=None):
        data = data or {}
        self.deep = int(data.get("deep", 60))
        self.some = int(data.get("some", 35))
        self.areas = {}
        for key, a in (data.get("areas") or {}).items():
            self.areas[key] = {
                "label": a.get("label", key),
                "skills": [str(s).lower() for s in a.get("skills", [])],
                "factions": [_faction_rule(f) for f in a.get("factions", [])],
                # Only members of at least this rank count, and they count as deep.
                "senior_factions": [_faction_rule(f) for f in a.get("senior_factions", [])],
                "classes": {norm(c) for c in a.get("classes", [])},
                "races": {norm(r) for r in a.get("races", [])},
                "lacking_note": bool(a.get("lacking_note", False)),
            }

    def levels(self, profile):
        """{area: NONE/SOME/DEEP}. The narrator knows everything."""
        if profile.narrator:
            return {key: DEEP for key in self.areas}
        out = {}
        for key, area in self.areas.items():
            level = NONE
            for s in area["skills"]:
                v = profile.skills.get(s, 0)
                if v >= self.deep:
                    level = max(level, DEEP)
                elif v >= self.some:
                    # Vanilla NPC skills run low; a class major skill at this level is their trade.
                    level = max(level, DEEP if s in profile.major_skills else SOME)
            senior = False
            in_faction = False
            for name, min_rank in area["factions"]:
                member, rank = profile.faction_rank(name)
                if member:
                    in_faction = True
                    if min_rank and rank >= min_rank:
                        senior = True
            for name, min_rank in area["senior_factions"]:
                member, rank = profile.faction_rank(name)
                if member and rank >= max(min_rank, 1):
                    senior = True
            has_class = profile.class_name in area["classes"]
            has_race = profile.race in area["races"]
            if senior or (in_faction and has_class):
                level = max(level, DEEP)
            elif in_faction or has_class or has_race:
                level = max(level, SOME)
            out[key] = level
        return out

    def note(self, levels):
        """The 'what you know and don't' note for an NPC's prompt."""
        deep = [self.areas[k]["label"] for k, v in levels.items() if v == DEEP]
        some = [self.areas[k]["label"] for k, v in levels.items() if v == SOME]
        lacking = [self.areas[k]["label"] for k, v in levels.items() if v == NONE and self.areas[k]["lacking_note"]]
        lines = []
        if deep:
            lines.append(f"You know a great deal about: {'; '.join(deep)}.")
        if some:
            lines.append(f"You know a fair amount about: {'; '.join(some)}.")
        if lacking:
            lines.append(
                f"You know only what common folk say about: {'; '.join(lacking)}. If asked for more, say what "
                "everyone says, admit you don't know, or name someone who would. Never recite scholarly detail "
                "you could not have learned.")
        lines.append("Your knowledge matches your station and upbringing: speak only of what someone like you would know.")
        return lines


def _faction_rule(text):
    """'Great House Hlaalu:5' -> ('Great House Hlaalu', 5): members of rank 5+ count as senior."""
    name, _, rank = str(text).partition(":")
    try:
        return name.strip(), int(rank) if rank.strip() else 0
    except ValueError:
        return name.strip(), 0


# ─── Quest stages ─────────────────────────────────────────────────────────

def _quest_reached(rule, quests, any_of=False):
    """'MS_FargothRing:100' is reached when that journal is at stage 100 or later.
    A list of rules is reached when all of them are (any_of: when one is)."""
    if isinstance(rule, list):
        results = [_quest_reached(r, quests) for r in rule]
        return any(results) if any_of else all(results)
    qid, _, stage = str(rule).partition(":")
    try:
        need = int(stage) if stage.strip() else 1
    except ValueError:
        need = 1
    have = (quests or {}).get(qid.strip().lower(), 0) if isinstance(quests, dict) else 0
    try:
        return int(have) >= need
    except (TypeError, ValueError):
        return False


# ─── The library ──────────────────────────────────────────────────────────

class Entry:
    def __init__(self, raw, source=""):
        self.id = str(raw["id"])
        self.text = str(raw["text"]).strip()
        self.keywords = [str(k).lower() for k in raw.get("keywords", [])]
        kb = raw.get("known_by", "everyone")
        self.known_by = [str(k) for k in (kb if isinstance(kb, list) else [kb])]
        self.rank = int(raw.get("rank", 0) or 0)
        self.depth = str(raw.get("depth", "common"))
        self.area = str(raw.get("area", ""))
        self.always = bool(raw.get("always", False))
        self.quest = raw.get("quest", "")
        self.until = raw.get("until", "")
        # world: only for people of that world ("cyrodiil"), or only for others ("!cyrodiil").
        # needs: only if that world is in the load order (news about it, wherever it is heard).
        self.world = str(raw.get("world", "") or "")
        self.needs = str(raw.get("needs", "") or "")
        self.source = source
        self.patterns = [re.compile(rf"(?<![\w']){re.escape(k)}(?![\w'])") for k in self.keywords]


class Library:
    def __init__(self, entries, expertise):
        self.entries = entries
        self.expertise = expertise

    @classmethod
    def load(cls, folder=LORE_DIR):
        entries, seen, problems = [], set(), []
        expertise = Expertise()
        if os.path.isdir(folder):
            for name in sorted(os.listdir(folder)):
                if not name.lower().endswith(".json"):
                    continue
                path = os.path.join(folder, name)
                try:
                    with open(path, "r", encoding="utf-8-sig") as f:
                        data = json.load(f)
                except Exception as e:
                    problems.append(f"{name}: {e}")
                    continue
                if name == EXPERTISE_FILE:
                    expertise = Expertise(data)
                    continue
                for raw in data.get("entries", []) if isinstance(data, dict) else []:
                    try:
                        entry = Entry(raw, name)
                    except Exception as e:
                        problems.append(f"{name}: bad entry {raw.get('id') if isinstance(raw, dict) else raw!r}: {e}")
                        continue
                    if entry.id in seen:
                        problems.append(f"{name}: entry id {entry.id!r} appears twice; keeping the first")
                        continue
                    seen.add(entry.id)
                    entries.append(entry)
        for p in problems:
            print(f"[LORE WARNING] {p}")
        return cls(entries, expertise)

    # -- who may know what ---------------------------------------------------

    def _belongs(self, entry, profile, close=False):
        """True if the NPC is in one of the entry's groups, False if in none, None for 'everyone'.
        close: only groups that make it the NPC's own business (locals, members, race),
        not merely living in the same land."""
        result = False
        for rule in entry.known_by:
            if close and rule.partition(":")[0].strip().lower() in ("everyone", "land"):
                continue
            kind, _, value = rule.partition(":")
            kind = kind.strip().lower()
            value = value.strip()
            if kind == "everyone":
                return None
            if kind == "land":
                if profile.landmass and profile.landmass == value.lower():
                    result = True
            elif kind == "locals":
                v = value.lower()
                if v and any(v == p or v in p for p in profile.places):
                    result = True
            elif kind == "faction":
                member, rank = profile.faction_rank(value)
                if member and rank >= entry.rank:
                    result = True
            elif kind == "race":
                if profile.race and profile.race == norm(value):
                    result = True
        return result

    def may_know(self, entry, profile, levels, quests=None):
        quests = profile.heard(quests)
        if entry.quest and not _quest_reached(entry.quest, quests):
            return False
        if entry.until and _quest_reached(entry.until, quests, any_of=True):
            return False
        if entry.world and (entry.world.lstrip("!") == profile.world) == entry.world.startswith("!"):
            return False
        if entry.needs == "cyrodiil" and not cyrodiil_world.installed() and profile.world != "cyrodiil":
            return False
        belongs = self._belongs(entry, profile)
        if profile.narrator:
            # The narrator knows everything about the land the player is in,
            # and what everyone knows elsewhere.
            return belongs is not False or entry.depth == "common" and _is_land_only(entry)
        if belongs is False:
            return False
        level = levels.get(entry.area, NONE) if entry.area else NONE
        if entry.depth == "common":
            return True
        if entry.depth == "specialist":
            # Their own town's, faction's or people's affairs, or some expertise in the area.
            return bool(self._belongs(entry, profile, close=True)) or level >= SOME
        if entry.depth == "scholar":
            return level >= DEEP
        return False

    # -- what's being talked about -------------------------------------------

    def select(self, profile, talk, quests=None, levels=None):
        """Entries for this reply. `talk` is the player's line plus the NPC's last reply."""
        if levels is None:
            levels = self.expertise.levels(profile)
        text = (talk or "").lower()
        allowed = [e for e in self.entries if self.may_know(e, profile, levels, quests)]
        always = [e for e in allowed if e.always and self._belongs(e, profile)][:MAX_ALWAYS]
        scored = []
        for i, e in enumerate(allowed):
            if e.always:
                continue
            score = sum(1 for p in e.patterns if p.search(text))
            if score:
                # An entry whose main subject (its first keyword) is being talked about
                # beats one that only mentions it in passing.
                if e.patterns[0].search(text):
                    score += 0.5
                # Equally good matches: the NPC's own place and faction first, then deeper entries.
                own = 0 if self._belongs(e, profile) else 1
                scored.append((-score, own, -DEPTHS.index(e.depth) if e.depth in DEPTHS else 0, i, e))
        scored.sort(key=lambda t: t[:4])
        return always + [t[4] for t in scored[:MAX_ENTRIES]]

    @staticmethod
    def news(profile, quests):
        """The Emperor's death, for those it has reached. Always there: everybody talks of it."""
        stage = (profile.heard(quests) or {}).get(cyrodiil_world.EMPEROR_DEAD)
        return cyrodiil_world.news_lines(int(stage), profile.close, profile.narrator) if stage else []

    def prompt_lines(self, profile, talk, quests=None):
        """The '### What You Know' section for an NPC prompt (always has the cutoff)."""
        levels = self.expertise.levels(profile)
        entries = self.select(profile, talk, quests, levels)
        lines = ["### What You Know"]
        if profile.narrator:
            lines.append(CUTOFF_LINE.replace("You know", "The world knows").replace("you have never heard of them", "never mention them"))
        else:
            lines.append(CUTOFF_LINE)
            lines.extend(self.expertise.note(levels))
        lines.extend(self.news(profile, quests))
        if entries:
            lines.append("Facts you know that bear on this conversation (use them naturally, in your own words, only if relevant):")
            lines.extend(f"- {e.text}" for e in entries)
        lines.append("")
        return lines, entries


def _is_land_only(entry):
    return all(r.partition(":")[0].strip().lower() == "land" for r in entry.known_by)


_LIBRARY = None
_LIBRARY_STAMP = None


def _stamp(folder):
    try:
        return tuple(sorted((n, os.path.getmtime(os.path.join(folder, n))) for n in os.listdir(folder) if n.endswith(".json")))
    except OSError:
        return ()


def library(folder=LORE_DIR):
    """The loaded library, reloaded when a lore file changes (so edits apply without a restart)."""
    global _LIBRARY, _LIBRARY_STAMP
    stamp = _stamp(folder)
    if _LIBRARY is None or stamp != _LIBRARY_STAMP:
        _LIBRARY = Library.load(folder)
        _LIBRARY_STAMP = stamp
        print(f"[LORE] Lore library: {len(_LIBRARY.entries)} entries, {len(_LIBRARY.expertise.areas)} knowledge areas.")
    return _LIBRARY
