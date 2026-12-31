# Living Morrowind lore library

Short lore entries that NPCs draw on in conversation. Each reply gets only the
few entries that match what's being talked about **and** fit the NPC: who would
know it (everyone, a land, the locals of a place, a faction, a race) and how
deep it goes (common, specialist, scholar). Files are read when the daemon
starts and again whenever one changes, so edits apply without a restart.

## Knowledge cutoff

Nothing after **3E 427**, the year the player arrives at Seyda Neen. Facts are
as they stand at the start of the game. Events of 3E 427 itself (the main
quest, Tribunal, Bloodmoon) are tagged with the journal stage that makes them
known (`quest`), and rumours stop applying once their quest is resolved
(`until`).

## Licence and credit

Each file says where its entries come from (`credit`). Entries adapted from the
**Unofficial Elder Scrolls Pages (UESP)**, https://en.uesp.net, are written in
our own words and are licensed under **Creative Commons Attribution-ShareAlike
2.5** (https://creativecommons.org/licenses/by-sa/2.5/), the same as UESP's
text; those files list the UESP pages they draw on. In-game book text is never
copied here. `expertise.json` and the mod's code are not covered by that licence.

## Rules for entries

* One to three sentences an NPC could plausibly say or know.
* No quest spoilers in common or local knowledge.
* Secret groups (Dark Brotherhood, Sixth House, the inner Thieves Guild) are
  rumour for outsiders and specialist knowledge for members.
* People in one land know other lands mostly as news and travellers' tales.

## Entry fields

```json
{
  "id": "dwemer-disappearance-common",
  "text": "The Dwemer vanished long ago, all at once, and left ruins full of machines that still kill trespassers.",
  "keywords": ["dwemer", "dwarves", "ruins"],
  "known_by": "everyone",
  "depth": "common",
  "area": "dwemer",
  "always": false,
  "quest": "",
  "until": ""
}
```

* `id`: unique and stable.
* `keywords`: lower-case words or phrases that make the entry relevant (whole-word matches).
* `known_by`: `everyone`, `land:vvardenfell` (also `solstheim`, `morrowind_mainland`,
  `skyrim`, `cyrodiil`, `oblivion`), `locals:Balmora` (matches the NPC's cell, town or
  region), `faction:Mages Guild` (the game's faction name; "Great House" may be left
  off), `race:Dunmer`. A list means any of them.
* `rank`: with `faction:`, the lowest rank that knows it (1 is the lowest rank).
* `depth`: `common` (anyone it applies to), `specialist` (belongs to the place or
  faction, or some expertise in `area`), `scholar` (deep expertise in `area`).
* `area`: a knowledge area from `expertise.json`.
* `always`: given to every NPC it applies to, whatever is being talked about
  (a short summary of their own town, who they are as a member of their faction).
* `quest`: `"Journal_ID:stage"` (or a list, all required): known only once the player's
  journal has reached that stage.
* `until`: the same form (a list means any): no longer known once reached.
* `world`: `cyrodiil` for people of the "Cyrodiil for OpenMW" mod's land only, `!cyrodiil` for
  everyone else (the Gold Coast entries written for Project Cyrodiil).
* `needs`: `cyrodiil` if it is only true with that mod in the load order (the fire at Kvatch).
