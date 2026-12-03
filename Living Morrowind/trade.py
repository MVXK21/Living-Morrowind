"""Living Morrowind: giving and trading items in chat.

Items only change hands through tags the AI adds to its reply:
  [GIVE_ITEM: item_id, count]     the NPC gives, pays or sells something to the player
  [REQUEST_ITEM: item_id, count]  the NPC asks for, accepts or buys something from the player
Both in one reply make a trade: the player gets one button to accept the whole deal.
The game then shows Accept/Give buttons in the dialogue window (sent_dialogue_chat.lua).

Until Dec 2026 the AI almost never used these tags: the rules were a long,
contradictory block at the end of a very long prompt (and forbade both tags in
one reply, so nothing could be bought or sold in one step). This module writes a
short, consistent section for every NPC, plus a focused reminder with the exact
item IDs whenever the player's words are about handing over, paying or trading.
"""

import re

_TRADE_WORDS = re.compile(
    r"\b(give|gift|giving|take (this|these|it)|here (you go|you are|is|are|'s)|here,? (take|have)|have (this|these|it)|"
    r"for you|pay|paid|payment|buy|sell|sold|trade|barter|swap|exchange|price|cost|how much|worth|gold|drakes?|"
    r"septims?|coins?|reward|bribe|lend|loan|borrow|owe|hand (it |them )?over|deal|offer|purchase|afford)\b",
    re.IGNORECASE)
_STOP = {"this", "that", "these", "those", "with", "your", "have", "here", "take", "give", "some", "will", "would",
         "want", "like", "from", "them", "they", "what", "much", "there", "about", "just", "into", "please", "glass",
         "bottle", "tall", "good", "fine", "nice", "little"}


def mentions_trade(text):
    return bool(_TRADE_WORDS.search(str(text or "")))


def _words(text):
    out = set()
    for w in re.findall(r"[a-z]+", str(text or "").lower()):
        if len(w) >= 4 and w not in _STOP:
            out.add(w[:-1] if len(w) > 4 and w.endswith("s") else w)
    return out


def _entry(item):
    name = re.sub(r"\s+", " ", str(item.get("name") or "")).strip() or str(item.get("id"))
    return f"{name} x{item.get('count', 1)} (ID: {item.get('id')})"


def matching_items(text, inventory, limit=6):
    """Inventory entries whose names share a word with the text (plus gold if money comes up)."""
    words = _words(text)
    # A bare number counts as money too: "Here you go, 500" (the user's game, Dec 3).
    money = re.search(r"\b(gold|drakes?|septims?|coins?|pay|paid|price|cost|buy|sell|reward|bribe|afford|cut|share|"
                      r"wage|fee|split)\b|\b\d{1,6}\b", str(text or ""), re.I)
    found = []
    for item in inventory or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        is_gold = str(item["id"]).lower().startswith("gold_")
        if (is_gold and money) or (words & _words(item.get("name"))):
            if _entry(item) not in found:
                found.append(_entry(item))
        if len(found) >= limit:
            break
    return found


def gold_of(who):
    """Gold carried, from the game's 'gold' field or the inventory list."""
    who = who if isinstance(who, dict) else {}
    try:
        if who.get("gold") is not None:
            return int(who["gold"])
    except (TypeError, ValueError):
        pass
    return sum(int(i.get("count") or 0) for i in who.get("inventory") or []
               if isinstance(i, dict) and str(i.get("id", "")).lower().startswith("gold_"))


def rules(player_line, player, target):
    """The '### Giving And Trading Items' prompt section for an NPC."""
    lines = [
        "### Giving And Trading Items",
        "- Items and gold only change hands through tags at the very end of your reply; the player then gets a "
        "button to accept. Saying you take or hand over something moves nothing without its tag.",
        "- When the player offers, hands or sells you something, or you ask for something they carry, add "
        "[REQUEST_ITEM: item_id, count]. Accepting a gift or a drink is a request too.",
        "- When you give, pay or sell the player something, add [GIVE_ITEM: item_id, count]. Gold is gold_001.",
        "- Buying or selling: put both tags in the same reply, for example [GIVE_ITEM: iron_dagger, 1] "
        "[REQUEST_ITEM: gold_001, 25]. The player accepts or declines the whole trade.",
        "- Use the exact item IDs shown after 'ID:' in the inventories above (copy them as written). Only ask for what the player carries; "
        "give what you own (or gold you can afford). No tags for idle talk about trade or prices.",
        f"- Gold (ID: gold_001): the player carries {gold_of(player)}, you carry {gold_of(target)}.",
    ]
    if mentions_trade(player_line):
        lines.append("- The player's last words are about giving, paying or trading. If you take or hand over "
                     "anything in this reply, the tags are required.")
        theirs = matching_items(player_line, (player or {}).get("inventory"))
        mine = matching_items(player_line, (target or {}).get("inventory"))
        if theirs:
            lines.append(f"- In the player's pack, matching their words: {'; '.join(theirs)}.")
        if mine:
            lines.append(f"- In your own pack, matching their words: {'; '.join(mine)}.")
    lines += ["- Never mention the tags or explain them in words.", ""]
    return lines


# ── safety net: the NPC agreed to a hand-over in words but left out the tags ─
# Seen in the user's game (Dec 3, DeepSeek): "Five hundred drakes... This one accepts, gladly."
# and no tag, so no button. When the player's words are about giving or trading and the
# reply has no item tags, a small second call reads the exchange and states what changes hands.

EXTRACT_SYSTEM = ("You read a short exchange from a role-playing game and report, in a fixed format, whether "
                  "items or gold change hands right now. You never role-play.")


def extraction_prompt(exchange, npc_name, player, target, player_line):
    """exchange: [(speaker, text), ...], oldest first, ending with the NPC's new reply."""
    talk = "\n".join(f"{who}: {text}" for who, text in exchange if text)
    theirs = matching_items(player_line + " " + " ".join(t for _, t in exchange[-2:]), (player or {}).get("inventory"), limit=10)
    mine = matching_items(player_line + " " + " ".join(t for _, t in exchange[-2:]), (target or {}).get("inventory"), limit=10)
    return (f"The exchange:\n{talk}\n\n"
            f"The player carries {gold_of(player)} gold (ID gold_001); {npc_name} carries {gold_of(target)} gold.\n"
            f"Possibly relevant items the player carries: {'; '.join(theirs) or 'none listed'}.\n"
            f"Possibly relevant items {npc_name} carries: {'; '.join(mine) or 'none listed'}.\n\n"
            f"In {npc_name}'s LAST reply, did {npc_name} accept something the player is handing over or offering "
            f"now, ask for something the player then agreed to give, or give, pay or sell something to the player "
            f"now? Promises for later, prices being discussed and refusals do not count.\n"
            "If something changes hands now, answer with one line per item:\n"
            "PLAYER_GIVES: item_id, count   (from the player to the character)\n"
            f"PLAYER_GETS: item_id, count    (from {npc_name} to the player)\n"
            "Use the exact IDs above (gold is gold_001). If nothing changes hands now, answer exactly: NONE")


_EXTRACTED = re.compile(r"PLAYER_(GIVES|GETS)\s*:\s*([^,\n]+?)\s*(?:,\s*(\d+))?\s*$", re.IGNORECASE | re.MULTILINE)


def parse_extraction(text):
    """The answer to extraction_prompt -> tag text for the addon ('[REQUEST_ITEM: ...] [GIVE_ITEM: ...]') or ''."""
    tags = []
    for kind, item_id, count in _EXTRACTED.findall(str(text or "")):
        item_id = item_id.strip().strip("'\"`")
        if not item_id or item_id.upper() == "NONE":
            continue
        tag = "REQUEST_ITEM" if kind.upper() == "GIVES" else "GIVE_ITEM"
        tags.append(f"[{tag}: {item_id}, {int(count or 1)}]")
    return " ".join(tags)
