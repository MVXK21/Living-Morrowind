# Living Morrowind

AI-driven NPCs, creatures and narrator for **OpenMW**, packaged as a drop-in **Mod Organizer 2** mod.

Talk to anyone in the world in your own words, right inside the normal dialogue menu. NPCs remember you, react to your gear, bounty, deeds and surroundings, trade and hand over items, and an evolving narrator chronicles your journey.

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
  paths.py                      MO2 / OpenMW Player path discovery
  tools/build_landmass_map.py   load-order scanner (also runnable by hand)
  tools/build_chat_plugin.py    rebuilds the Chat topic plugin
build_release.py           packages the mod into dist/Living Morrowind <version>.zip
```

See [`Living Morrowind/README.txt`](Living%20Morrowind/README.txt) for customization and troubleshooting.

## Building a release

```
python build_release.py 1.2.0
```

## Credits

- **BooskTheBold**: author of [Sentient Morrowind](https://www.nexusmods.com/morrowind/mods/60221), the original mod this is built on: the AI daemon, OpenMW Lua scripts, dialogue UI, memory system and prompt design. Released with open permissions; please support the original.
- Living Morrowind changes (landmass awareness, in-menu chat, MO2 packaging, fixes): MVXK21.
- The lore library (`Living Morrowind/lore/`) is adapted from the [Unofficial Elder Scrolls Pages (UESP)](https://en.uesp.net), written in our own words and licensed under [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/); see `Living Morrowind/lore/README.md`. This licence covers only that folder.
- Landmass detection reads data from [Tamriel Rebuilt](https://www.tamriel-rebuilt.org/), [Project Cyrodiil and Skyrim: Home of the Nords](https://www.project-tamriel.com/), and Tomb of the Snow Prince when they're in your load order; no files from those mods are included.
