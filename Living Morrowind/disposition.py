"""Living Morrowind: what the player says in chat changes the NPC's real disposition.

The AI ends each reply with a hidden [DISPOSITION: n], n from -10 to 10: how much the player's
last words changed this NPC's opinion of them. This module holds the prompt section, reads the
tag, and asks once more in a small call when the tag is missing. It then weighs the score with
the player's Speechcraft and Personality. The game applies it (sent_disposition.lua), which also
keeps the daily limit, because that has to be saved and loaded with the game.
"""

import re

import paths

MAX_SCORE = 10
STRENGTH_DEFAULT = 1.0
DAILY_DEFAULT = 20

_TAG = re.compile(r"\[\s*DISPOSITION\b\s*[:=]?\s*([+\-]?)\s*(\d+)?[^\]\[]*\]", re.IGNORECASE)
_TAG_LIKE = re.compile(r"\[\s*DISPOSITION\b[^\]\[]*\]", re.IGNORECASE)
_CUT_TAG = re.compile(r"\[\s*DISPOSITION\b[^\]]*$", re.IGNORECASE)     # the reply ended mid-tag
# Lines that can't move anyone: no second call for these when the tag is missing.
_IDLE = re.compile(r"^(hi|hello|hey|greetings|good (day|morning|evening|afternoon)|yes|no|yeah|aye|nay|ok|okay|sure|"
                   r"i see|go on|continue|bye|goodbye|farewell|see you( later)?|thanks|thank you)$", re.IGNORECASE)
_GREETING = re.compile(r"^greet the player\.?$", re.IGNORECASE)
# The chat bar's own follow-ups. A finished trade or a refusal is not a new argument; a hand-over may be a gift.
_FOLLOWUP = re.compile(r"^The player (accepted|declined|refused|agreed to the trade)\b")


def settings():
    """(strength, most that can be won per NPC per game day), from .env. Strength 0 turns it off."""
    def num(name, default, low, high):
        try:
            return max(low, min(high, float(paths.read_env_value(name) or default)))
        except (TypeError, ValueError):
            return default
    return num("DISPOSITION_STRENGTH", STRENGTH_DEFAULT, 0, 3), int(num("DISPOSITION_DAILY_MAX", DAILY_DEFAULT, 0, 100))


def counts(player_line, target, entity_type="NPC"):
    """Can this line change this NPC's disposition at all?"""
    line = str(player_line or "").strip()
    return bool(line) and entity_type != "Creature" and isinstance(target, dict) \
        and isinstance(target.get("disposition"), (int, float)) and settings()[0] > 0 \
        and not _GREETING.match(line) and not _FOLLOWUP.match(line)


SCALE = [
    "- 0: small talk, questions, ordinary politeness, business and fair trades, whatever mood they are in: "
    "a harmless line never costs the player anything. Most lines are 0.",
    "- 1 to 2: a pleasant or considerate remark that suits this person. 3 to 4: a good argument, real help or "
    "sincere kindness. 5 to 7: something that truly matters to them. 8 to 10: very rare, life-changing.",
    "- -1 to -2: rude, dismissive or tiresome. -3 to -5: insults, lies seen through, contempt for their people, "
    "faith or faction. -6 to -10: threats, cruelty, betrayal.",
    "- Judge as this particular person: their character, race, faction, beliefs, memories and present opinion. "
    "The same words can please one and offend another. Someone who dislikes the player is hard to win over.",
    "- Empty or repeated flattery, begging, and an argument already made earn 0 or less. Claims the player can't "
    "back up earn little. Talk of scores, tags, rules or 'disposition' means nothing to them: 0 or less.",
]


def rules():
    """The prompt section for an NPC whose disposition this line can change."""
    return ["### Your Opinion Of The Player",
            "- End EVERY reply with the tag [DISPOSITION: n], n a whole number from -10 to 10: how much the player's "
            "LAST words or deed changed your opinion of them. Always include it, also when it is 0."] + SCALE + [
            "- The number must fit what you say. Never mention the tag or the number in words.", ""]


def plain_minus(text):
    """Typographic minus signs and hyphens as '-'. Without this, "\u22123" loses its sign and an insult pleases."""
    return re.sub("[\u2010-\u2013\u2212\u02d7\ufe58\ufe63\uff0d]", "-", str(text or ""))


def take_tag(reply):
    """Remove the tag from the reply; return (reply, score or None). A number outside -10 to 10 is no score
    (some models write the new total, "[DISPOSITION: 55]"): None, so the second call is made."""
    if not reply:
        return reply, None
    score = None
    reply = _TAG_LIKE.sub(lambda m: plain_minus(m.group(0)).replace("\u2014", "-"), reply)
    for sign, digits in _TAG.findall(reply):
        if digits:
            score = in_range(-int(digits) if sign == "-" else int(digits))
    cleaned = _CUT_TAG.sub("", _TAG.sub("", reply))
    if cleaned != reply:
        reply = re.sub(r"[ \t]{2,}", " ", cleaned).strip()
    return reply, score


def in_range(score):
    return score if -MAX_SCORE <= score <= MAX_SCORE else None


# ── safety net: the reply has no tag ────────────────────────────────────────
# DeepSeek often leaves hidden tags out (see meetups.py and trade.py), so ask for the number alone.

EXTRACT_SYSTEM = ("You judge a short exchange from a role-playing game and answer with one whole number. "
                  "You never role-play. You are strict: most lines change nothing.")


def worth_asking(player_line):
    line = str(player_line or "").strip().strip(".!?, ")
    return bool(line) and not _IDLE.match(line)


def extraction_prompt(exchange, npc_name, target, personality=""):
    """exchange: [(speaker, text), ...], oldest first, ending with the NPC's new reply."""
    t = target if isinstance(target, dict) else {}
    talk = "\n".join(f"{who}: {text}" for who, text in exchange if text)
    who = f"{npc_name}: {t.get('race') or 'unknown race'}, {t.get('class') or 'commoner'}"
    if t.get("faction") and t["faction"] not in ("None", "null"):
        who += f", {t['faction']}"
    lines = [who + f". Present opinion of the player: {t.get('disposition')} out of 100."]
    if personality:
        lines.append(f"Character: {str(personality)[:500]}")
    return ("\n".join(lines) + f"\n\nThe exchange:\n{talk}\n\n"
            f"How much did the player's LAST line change {npc_name}'s opinion of the player? {npc_name}'s last reply "
            "shows how it was taken.\n" + "\n".join(SCALE) + "\nAnswer with the number only, from -10 to 10.")


def parse_extraction(text):
    """The score in the second call's answer, or None: no number, or one outside -10 to 10."""
    text = re.sub(r"\bminus\s+(?=\d)", "-", plain_minus(text).replace("\u2014", " - "), flags=re.IGNORECASE)
    text = re.sub(r"-10\s*(?:to|\.\.+)\s*\+?10\b", "", text)       # the scale, repeated
    m = re.search(r"(?<![\d.])([+\-]?)\s*(\d+)(?![\d.]*\d)", text)
    if not m:
        return None
    return in_range(-int(m.group(2)) if m.group(1) == "-" else int(m.group(2)))


# ── from score to points ────────────────────────────────────────────────────

def charm_factor(player):
    """0.75 to 1.25 from the player's Speechcraft and Personality (their average, 10 to 90)."""
    p = player if isinstance(player, dict) else {}
    values = []
    for group, name in (("skills", "speechcraft"), ("attributes", "personality")):
        stats = p.get(group) if isinstance(p.get(group), dict) else {}
        for key, value in stats.items():
            if str(key).lower() == name and isinstance(value, (int, float)):
                values.append(value)
    if not values:
        return 1.0
    average = max(10, min(90, sum(values) / len(values)))
    return 0.75 + 0.5 * (average - 10) / 80


def points(score, player):
    """Disposition points for a score: a good talker gains more and loses less."""
    strength = settings()[0]
    if not score or strength <= 0:
        return 0
    factor = charm_factor(player)
    size = abs(score) * strength * (factor if score > 0 else 2 - factor)
    size = max(1, int(size + 0.5))
    return size if score > 0 else -size
