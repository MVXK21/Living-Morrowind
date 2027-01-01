# Living Morrowind

AI-driven NPCs, creatures and narrator for **OpenMW**, packaged as a drop-in **Mod Organizer 2** mod.

Talk to anyone in the world in your own words, right inside the normal dialogue menu. NPCs remember you, react to your gear, bounty, deeds and surroundings, trade and hand over items, travel with you and meet you where you ask, and an evolving narrator chronicles your journey.

## What's new in 1.4.0

- **Win people over by talking.** What you say in chat now changes an NPC's real disposition toward you, up or down. They judge your words as the person they are, with what they know and remember of you, so a compliment that pleases one can annoy another. It is an alternative to the Persuasion menu, bribes and charm spells, and it counts for everything disposition counts for: prices, services, and whether they will travel with you or meet you. See [Winning people over](#winning-people-over).
- **With sensible limits.** You can win at most 20 points per NPC per game day, less as you near 100, and repeated flattery backfires. Losses have no limit. Speechcraft and Personality help a little, and winning someone over trains Speechcraft. You can change the strength and the daily limit, or turn it off, in the `.env` file.
- **Ready for Cyrodiil.** Living Morrowind works with my other mod, [Cyrodiil: Starry Heart of Nirn](https://github.com/MVXK21/cyrodiil-for-openmw) (Cyrodiil for OpenMW). Its people know their towns, homes, lore and news, and followers and meetings work there. Nothing to set up, and you don't need it: without it nothing changes. See [below](#cyrodiil-starry-heart-of-nirn).

## What's new in 1.3.1

- **Women are women.** The mod told the AI that every NPC, and every female player character, was male. Both are now right, in existing saves too.
- **Personalities last.** NPCs got a new personality every time you saved or loaded. They now keep the one they have, which also saves an AI request per NPC each session. NPCs whose personality was written for the wrong gender get a new one the next time you talk to them. The narrator's evolving persona carries over as well.
- **Local only.** The companion program no longer accepts connections from your network, only from your own PC, so Windows shouldn't ask for firewall access any more.

Thanks to the player who reported the gender and network problems and tracked down their causes.

## What's new in 1.3.0

- **Followers:** ask an NPC in chat to travel with you. Whether they agree depends on their disposition toward you (50 or more by default) and their duties: quest-givers, story-critical NPCs and NPCs with scripts of their own stay put, while guild members, trainers, guards, traders and townsfolk can come along. Ask them to wait, to come along again, or to go home: they walk away (indoors, out through a door) and return to their own place and routine once you can't see them. While they travel with you they can't die, they catch up after Recall or Intervention, and up to 3 can follow you at once.
- **Meeting up:** ask an NPC to meet you somewhere at a certain time ("Meet me at the Eight Plates tomorrow at noon") and they really go there: a town, a building in a town, a fort, cave, shrine or other named place, or "here". They wait about 3 game hours, stay a while once you arrive, and remember if you stood them up. You can send a follower on ahead; they rejoin you when you arrive.
- **Giving and trading that works:** NPCs now reliably ask for, accept, give and sell items and gold. Buttons appear above the chat box (Give, Accept, or Trade for a two-way deal) and nothing changes hands until you click. NPCs give from their own pack, and you can only give what you carry.
- **NPCs know the date and time,** so "tomorrow evening" or "at the eighth bell" mean something, and they know when it's night.
- **Tag safety nets:** some AI models agree to follow, meet or trade in words but leave out the instruction the game acts on. When that happens on a turn where it matters, Living Morrowind makes one small extra check and acts anyway.
- **Fixes:** NPCs now see their real disposition toward you (it was never sent before), your gold is always included in what NPCs can see, item IDs from other mods (such as filled bottles) are read correctly, and the campaign summary has room to finish instead of being cut off.

## What's new in 1.2.0

- **A lore library, scoped to each NPC:** about 400 short entries written from [UESP](https://en.uesp.net) cover history, the Tribunal and the Daedra, the Great Houses and guilds, towns and regions, daily life, creatures, magic and the Dwemer, for Vvardenfell, Solstheim, Tamriel Rebuilt's mainland, Skyrim: Home of the Nords and Project Cyrodiil. Each reply gets only the few entries that fit the topic and the speaker: their faction and rank, skills, class, race and home town decide what they know, so a farmer gives you the common tale and a Telvanni master the scholar's version.
- **Knowledge cutoff of 3E 427:** NPCs know the world as it stands when you arrive, and never speak of later eras. Big events of 3E 427 (the Nerevarine, the Hortator, Dagoth Ur, Mournhold, Raven Rock, the Bloodmoon) become news only once your journal shows they happened, and local rumours stop once their quest is done.
- **NPCs know their own faction and rank,** which they didn't before.
- **Optional OpenRouter support** for paid models of your choice; free Gemini stays the default. Thinking models are kept fast and cheap by default (`OPENROUTER_REASONING`).
- **Dunmer slang stays with the Dunmer:** only Dark Elves say sera, muthsera, n'wah, s'wit or call you outlander.
- **Fixes:** the landmass map no longer ends up empty when MO2's OpenMW Player saves `openmw.cfg` without its plugin list (it falls back to MO2's `loadorder.txt`), and saving the game no longer sends the daemon a message too long for `openmw.log`, so saves are recorded reliably. NPCs no longer echo raw game placeholders like `%PCRace` from Tamriel Rebuilt lines, and Tamriel Data races show their real names (Reachman, not `T_Sky_Reachman`).

## What's new in 1.1.0

- **Chat in the vanilla dialogue menu:** click the `* Chat *` topic, click the input bar, and type. Replies appear in the normal dialogue history, and regular topics stay available.
- **Real weapon awareness:** NPCs only react to a weapon that is actually drawn, not one that is merely equipped.
- **More reliable replies:** busy AI models fail over quickly, late replies still appear, and failed attempts stay out of NPC memory.
- **No hotkey accidents:** mod hotkeys such as lockpick and torch keys are blocked while the dialogue menu is open.

## Location awareness

Living Morrowind knows **where you are**. Every landmass in your load order is detected automatically:

| Land | From | NPCs talk about |
| --- | --- | --- |
| Vvardenfell | vanilla | ash storms (only during a real Ashstorm), the Blight, Great Houses, the Tribunal |
| Solstheim | Bloodmoon / Tomb of the Snow Prince | snow and blizzards, the Skaal, rieklings, Fort Frostmoth, Raven Rock |
| Mainland Morrowind | Tamriel Rebuilt | Houses Indoril and Dres, Mournhold, Necrom, Old Ebonheart |
| Skyrim | Skyrim: Home of the Nords, New Windhelm | jarls, Reachmen, Nordic barrows, Windhelm |
| Cyrodiil | Project Cyrodiil | the Gold Coast, Anvil, Colovian wine, the Nine Divines |
| Oblivion | Daedric-realm mods | the realm's Daedric Prince |

Based on [**Sentient Morrowind**](https://www.nexusmods.com/morrowind/mods/60221) by **BooskTheBold** (released with open permissions), with landmass awareness, an MO2-friendly layout and stability fixes.

## Install (MO2 + OpenMW Player)

1. Download `Living Morrowind <version>.zip` from [Releases](../../releases) and install it in MO2 like any other mod. Enable it.
2. In the Plugins tab, make sure `living_morrowind.omwscripts` and `living_morrowind_chat.esp` are enabled.
3. Disable Sentient Morrowind if you had it; Living Morrowind replaces it.

**Requirements:** OpenMW 0.51 (tested; 0.49 and 0.50 are untested for in-menu chat), [Python 3.10+](https://www.python.org/downloads/) (tick *Add python.exe to PATH*), and a free [Google Gemini API key](https://aistudio.google.com/).

## Play

1. In MO2, right-click **Living Morrowind** and choose **Open in Explorer**.
2. Double-click **`Launch Living Morrowind.bat`**. The first run asks for your Gemini API key and saves it to `.env`. Keep the window open.
3. Launch OpenMW from MO2 as usual and talk to any NPC.
4. Click **`* Chat *`** in the topic list, click the input bar, type, and press **Enter**. Click any normal topic whenever you like, then click the bar to keep chatting.
5. Outside dialogue, look at an NPC or creature and press **K** for the AI window. With nobody targeted, **K** opens the narrator.

You can drag the input bar by its **Say:** label.

The daemon finds your MO2 install, the active profile, its `openmw.cfg` and the `openmw.log` OpenMW Player uses. It then builds a landmass map of your load order in the background, and rebuilds it whenever the load order changes.

## Install without MO2

Extract the zip to a folder of its own (for example `C:\Games\Living Morrowind`) and add it to OpenMW, either in the OpenMW Launcher's **Data Files** tab (then tick `living_morrowind.omwscripts` and `living_morrowind_chat.esp`), or in `openmw.cfg`:

```
data="C:/Games/Living Morrowind"
content=living_morrowind_chat.esp
content=living_morrowind.omwscripts
```

Then run `Launch Living Morrowind.bat` from that folder and start OpenMW normally. Extracting into Morrowind's `Data Files` also works, and other mod managers work as long as the mod ends up as an OpenMW data folder.

Without MO2 the daemon reads `openmw.cfg` and `openmw.log` from OpenMW's standard config folder:

| OS | Folder |
| --- | --- |
| Windows | `Documents\My Games\OpenMW` (OneDrive Documents too) |
| Linux | `~/.config/openmw` (Flatpak: `~/.var/app/org.openmw.OpenMW/config/openmw`) |
| macOS | `~/Library/Preferences/openmw` |

If yours are elsewhere, set `OPENMW_CFG=` and `OPENMW_LOG=` in `.env`.

**If NPCs never answer on a manual install** (for example, the game on D: and `openmw.log` on C:): the daemon window shows `Detected active OpenMW log: <path>` at startup. If that's missing or wrong, add your real paths to `.env`, with forward slashes, then restart the launcher:

```
OPENMW_LOG=C:/Users/<you>/Documents/My Games/OpenMW/openmw.log
OPENMW_CFG=C:/Users/<you>/Documents/My Games/OpenMW/openmw.cfg
```

### Linux and macOS (untested)

The `.bat` launcher is Windows-only. Install the mod as above, copy `env_template.txt` to `.env` and add your Gemini API key, then run `python3 main.py` in the mod folder. This should work but hasn't been tested on those systems yet; please open an issue if it doesn't.

**Coming from Sentient Morrowind?** Copy `scripts/sentient_morrowind/worlds/` from the old mod into `scripts/living_morrowind/worlds/` and your saves keep their NPC memories.

## Cyrodiil: Starry Heart of Nirn

Living Morrowind supports the [Cyrodiil: Starry Heart of Nirn](https://github.com/MVXK21/cyrodiil-for-openmw) mod, which adds the whole of Cyrodiil as land in Oblivion's file format. It is recognised in the load order; nothing needs setting up, and nothing changes without it. NPCs know their town or region and the nearest landmark, know their own home (its inns, shops, customs and news), and followers and meetings work there and between the two lands.

How it works: `cyrodiil_world.py` reads `CyrodiilWorld.esm` when the landmass map is built (towns, interiors, landmarks, and the exact spots where doors put people). In the game, `lm_world.lua` tells the worlds apart, so that homes and meeting spots are remembered together with their world. The lore is in `lore/cyrodiil_province.json` and follows the first Pocket Guide to the Empire where sources differ.

## Giving and trading

Offer something, ask for something, or haggle in chat ("Here, have a drink", "I'll buy that dagger for 20 drakes"). When the NPC agrees, buttons appear above the chat box: **Give**, **Accept**, or **Trade** (both ways at once), with Refuse/Decline. Nothing changes hands until you click. NPCs give from their own pack (a reward they don't carry is created); you can only give what you carry; quest items and artifacts are protected.

How it works: the AI adds `[GIVE_ITEM: id, count]` and/or `[REQUEST_ITEM: id, count]`; `trade.py` gives every NPC a short rule section and, when the player's words are about giving or trading, a reminder listing the matching item IDs from both inventories.

## Winning people over

What you say in chat changes an NPC's real disposition toward you, as an alternative to the Persuasion menu, bribes and charm spells. The NPC judges your words as the person they are: character, race, faction, beliefs and memories of you.

- Good arguments, real help and kindness raise it; insults, threats and lies lower it. Small talk and fair trades change nothing, and empty or repeated flattery backfires.
- At most 20 points can be won per NPC per game day, and gains shrink near 100. Losses have no limit.
- Speechcraft and Personality change the result by up to 25%, and winning someone over trains Speechcraft.
- `.env`: `DISPOSITION_STRENGTH` (default 1; 0 turns it off, up to 3) and `DISPOSITION_DAILY_MAX` (default 20).

How it works: the AI ends each reply with a hidden `[DISPOSITION: n]` from -10 to 10; if it leaves the tag out, one small extra call asks for the number. `disposition.py` turns the score into points, and `sent_disposition.lua` (global) applies them to the NPC's base disposition, keeps the daily limit in your save, and makes sure vanilla persuasion in the same conversation isn't counted twice.

## Followers

Ask an NPC in chat to travel with you. They agree only if it suits them and their disposition toward you is at least 50 (`FOLLOWER_DISPOSITION` in `.env`); quest-givers (found from the load order's own dialogue: lines for that NPC that update the journal), essential NPCs and NPCs with scripts of their own (other mods' companions) always stay put. Tamriel Rebuilt's shared `T_ScNpc_*` scripts and vanilla `nolore` don't count, so ordinary guild members, trainers and townsfolk can join. At most 3 follow you at once (`FOLLOWER_MAX`).

- Ask a follower to **wait** and they stay; ask them to come along and they follow again.
- Tell them to **go home** and they walk away, then return to their own place and routine once you can't see them.
- While following they can't die: a huge health pool, killing blows softened, health topped up. OpenMW Lua can't set the record's essential flag on an existing NPC, so this is a stand-in; lava, long falls or drowning could still rarely kill one.
- Followers left behind (Recall, Intervention, or an NPC-schedule mod moving them) catch up after a few seconds.

How it works: the daemon decides whether the NPC may agree (disposition, duties, party size) and tells the AI; the AI's `[FOLLOW]`, `[WAIT]` or `[DISMISS]` tag is checked again before the game acts on it. In the game, `sent_followers.lua` (global) attaches `lm_follower.lua` to the NPC, which follows, waits or walks away, and restores the NPC's original AI packages and health before they're sent home.

## Meeting up

Ask an NPC in chat to meet you somewhere at a certain time ("Meet me at the Eight Plates tomorrow at noon"). The same NPCs who would follow you agree (disposition and duties as above). At the time, they really go there and wait about 3 game hours (`MEETUP_WAIT_HOURS` in `.env`).

- **Places:** any named place in the load order. A town: they wait in its centre. A building in a town: just inside its entrance. A fort, cave, shrine or other named site: outside its entrance. "Here": the spot where you stood when you asked.
- NPC prompts now include the in-game date and time, so "tomorrow evening" or "at noon" works. A message confirms where and when.
- If you're with them when it's time to go, they walk off out of sight first; if you're already waiting at the place, they arrive out of sight and walk up.
- Once you arrive they stay at least 2 more hours; ask them along and they become a follower, say goodbye and they go home. Don't show up and they go home and remember being stood up. Ask them to change or call off the meeting at any time.

How it works: the AI agrees with `[MEET: place | day | hour]` (or `[CANCEL_MEET]`); the daemon (`meetups.py`) checks that the NPC may agree, finds the place in the landmass map, and turns day and hour into a game time. In the game, `sent_meetups.lua` (global) keeps the appointments, finds the exact spot from the cell's doors and path grid, and moves the NPC; `lm_follower.lua` makes them walk off, wait at the spot, and restores them afterwards.

## Optional: other models through OpenRouter (paid)

Free Google Gemini is the default. To use a different model, create a key at [OpenRouter](https://openrouter.ai/keys) and pick a model ID at [openrouter.ai/models](https://openrouter.ai/models). OpenRouter is paid per reply at the chosen model's price.

Enter the `sk-or-` key when `Launch Living Morrowind.bat` asks for a key (delete `.env` first to be asked again) and it will ask for the model ID, or set it in `.env` yourself:

```
AI_PROVIDER=openrouter
OPENROUTER_API_KEY=sk-or-...
OPENROUTER_MODEL=provider/model-name
OPENROUTER_FALLBACK_MODEL=provider/other-model   # optional
OPENROUTER_REASONING=none                        # optional: none (default), low, medium, high, or default
```

`none` turns off a thinking model's hidden reasoning, which keeps NPC replies fast and cheap. If a model can't turn it off, Living Morrowind gives it extra room to think and answer.

Set `AI_PROVIDER=gemini` to switch back. Existing `.env` files with only `GEMINI_API_KEY` keep working unchanged.

## Repository layout

```
Living Morrowind/          the mod (this folder is what goes in MO2's mods/)
  Launch Living Morrowind.bat   starts the AI daemon
  living_morrowind.omwscripts   OpenMW script registration
  living_morrowind_chat.esp     adds the Chat topic to the dialogue menu
  scripts/living_morrowind/     OpenMW Lua scripts + editable config/
  main.py, prompt_generator.py  AI daemon
  landmass.py                   land profiles, location resolver, prompt rewriting
  landmass_autobuild.py         keeps landmass_map.json in sync with the load order
  chat_layout.py                docks the chat bar to the saved dialogue window
  disposition.py                chat that changes disposition
  cyrodiil_world.py             support for the Cyrodiil mod
  paths.py                      MO2 / OpenMW Player path discovery
  tools/build_landmass_map.py   load-order scanner (also runnable by hand)
  tools/build_chat_plugin.py    rebuilds the Chat topic plugin
build_release.py           packages the mod into dist/Living Morrowind <version>.zip
```

See [`Living Morrowind/README.txt`](Living%20Morrowind/README.txt) for customization and troubleshooting.

## Building a release

```
python build_release.py 1.4.0
```

## Credits

- **BooskTheBold**: author of [Sentient Morrowind](https://www.nexusmods.com/morrowind/mods/60221), the original mod this is built on: the AI daemon, OpenMW Lua scripts, dialogue UI, memory system and prompt design. Released with open permissions; please support the original.
- Living Morrowind changes (landmass awareness, in-menu chat, MO2 packaging, fixes): MVXK21.
- The lore library (`Living Morrowind/lore/`) is adapted from the [Unofficial Elder Scrolls Pages (UESP)](https://en.uesp.net), written in our own words and licensed under [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/); see `Living Morrowind/lore/README.md`. This licence covers only that folder.
- Landmass detection reads data from [Tamriel Rebuilt](https://www.tamriel-rebuilt.org/), [Project Cyrodiil and Skyrim: Home of the Nords](https://www.project-tamriel.com/), and Tomb of the Snow Prince when they're in your load order; no files from those mods are included.
