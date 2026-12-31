================================================================================
                              LIVING MORROWIND
            AI-driven NPCs, creatures and narrator for OpenMW
                               (Nexus edition)
================================================================================

Talk to anyone in the world in your own words. NPCs remember you, react to your
gear, bounty, deeds and surroundings, trade and hand over items, and an evolving
narrator chronicles your journey.

Living Morrowind knows WHERE you are. On Vvardenfell people grumble about ash
storms (only when there really is one); on Solstheim it is snow and rieklings; on
the Morrowind mainland (Tamriel Rebuilt) it is Great House Indoril and Dres; in
Skyrim (Skyrim: Home of the Nords, New Windhelm...) it is jarls and Reachmen; on
Cyrodiil's Gold Coast (Project Cyrodiil) it is Colovian wine and the Nine. Your
load order is scanned automatically, so every landmass mod you have is covered.

Based on Sentient Morrowind by BooskTheBold (open permissions), with landmass
awareness, a Mod Organizer 2 friendly layout, and stability fixes.
Original mod: https://www.nexusmods.com/morrowind/mods/60221

--------------------------------------------------------------------------------
REQUIREMENTS
--------------------------------------------------------------------------------
  1. OpenMW 0.51 (tested; 0.49 and 0.50 are untested for in-menu chat).
  2. Mod Organizer 2 with the "OpenMW Player" plugin (standard in OpenMW
     modlists such as NEMAS). Manual installs also work; see the end of this file.
  3. Python 3.10 or newer: https://www.python.org/downloads/
     During setup, tick "Add python.exe to PATH".
  4. A free Google Gemini API key: https://aistudio.google.com/  -> "Get API key"

--------------------------------------------------------------------------------
INSTALL (MO2)
--------------------------------------------------------------------------------
  1. In MO2, install the Living Morrowind archive like any other mod
     (Install a new mod from an archive, or drag it into the mod list) and tick it.
  2. In the Plugins tab, make sure these are enabled:
       - living_morrowind.omwscripts
         (shown as "living_morrowind.omwscripts.esp" with OpenMW Player)
       - living_morrowind_chat.esp

  Do NOT enable Sentient Morrowind at the same time. Living Morrowind replaces it.

  Coming from Sentient Morrowind? Copy the folder
      scripts/sentient_morrowind/worlds   (from the old mod)
  to  scripts/living_morrowind/worlds     (in this mod)
  and your existing saves keep their NPC memories.

--------------------------------------------------------------------------------
PLAY
--------------------------------------------------------------------------------
  1. In MO2, right-click Living Morrowind -> "Open in Explorer".
  2. The first time only: open "PASTE YOUR GEMINI API KEY HERE.txt", replace
     its last line with your Gemini API key, and save.
  3. Double-click "Start Living Morrowind.py". Leave its window open while you
     play. If it opens in a text editor, right-click it, Open with, and pick
     Python.
  4. Launch OpenMW from MO2's executable list as usual.
  5. In the normal dialogue menu, click the "* Chat *" topic, click the box
     that appears, type, and press Enter. Replies appear in the dialogue history.
     You can drag the bar by its "Say:" label. Hotkeys from other mods are
     blocked while the dialogue menu is open.
  6. Outside dialogue, look at an NPC or creature and press K for the AI window.
     Press K with nobody targeted for the narrator. ESC or Goodbye closes the window.

  Your key is copied into this folder's private .env file, so updating the mod
  never loses it.

--------------------------------------------------------------------------------
WHAT HAPPENS AUTOMATICALLY
--------------------------------------------------------------------------------
  - The daemon finds your MO2 install and active profile, reads that profile's
    openmw.cfg (your load order) and watches the openmw.log OpenMW writes,
    wherever OpenMW Player puts it (profile folder, local saves, or Documents).
  - On first start, and whenever your load order changes, it builds
    landmass_map.json: every exterior cell and interior in your load order mapped
    to Vvardenfell / Solstheim / mainland Morrowind / Skyrim / Cyrodiil / Oblivion.
    This takes a few seconds and runs in the background.
  - Conversations, memories and personalities are stored per save in
    scripts/living_morrowind/worlds/ inside this mod folder.

--------------------------------------------------------------------------------
CUSTOMIZING
--------------------------------------------------------------------------------
  scripts/living_morrowind/config/
    custom_npc_instructions.json        how NPCs talk and behave
    custom_creature_instructions.json   creatures
    custom_narrator_instructions.json   the narrator
    custom_campaign_rules.json          summaries, journal, humor
    custom_mod_instructions.json        your own extra rules
    custom_lore.json                    world lore; "landmass_lore" sets what
                                        NPCs believe about each land
  lore/                                 the lore library: short facts NPCs know,
                                        each tagged with who would know it
                                        (see lore/README.md); lore/expertise.json
                                        sets what each class, faction and skill
                                        level knows about
  landmass.py                           climate, wildlife, faiths and taboos per
                                        land; region -> land table
  .env                                  created by the launcher: your API key,
                                        plus optional model names and
                                        OPENMW_CFG / OPENMW_LOG overrides for
                                        unusual setups (see env_template.txt)
  addons/                               drop-in Python addons

--------------------------------------------------------------------------------
CYRODIIL: STARRY HEART OF NIRN
--------------------------------------------------------------------------------
  Living Morrowind supports the mod "Cyrodiil: Starry Heart of Nirn" (Cyrodiil
  for OpenMW), which adds the whole of Cyrodiil. There is nothing to
  set up: it is recognised in your load order.

  - NPCs know which town or region they are in, from the snows of Bruma to the
    marshes of Blackwood, and what is nearby.
  - They know their own home: its inns, shops, customs and news.
  - Followers and meetings work there and between Cyrodiil and Morrowind.
    Dismissed followers go home, whichever land that is in.
  - The lore is the old lore: jungle and rivers, a mystical east and a
    soldierly west, in the year 3E 427.

--------------------------------------------------------------------------------
WINNING PEOPLE OVER (OR NOT)
--------------------------------------------------------------------------------
  What you say in chat changes how much an NPC likes you: their real
  disposition, the bar in the dialogue window. It is a way to raise it without
  the Persuasion menu, bribes or charm spells, and a way to ruin it.

  - The NPC judges your words as the person they are: character, race,
    faction, beliefs and what they remember of you. A compliment that pleases
    a vain noble can annoy an Ashlander.
  - Good arguments, real help and kindness raise it. Insults, threats and
    lies lower it. Small talk and fair trades change nothing, and empty or
    repeated flattery soon backfires.
  - A line in the dialogue window tells you when it changes.
  - You can win at most 20 points per NPC per game day, and less as you near
    100. There is no limit on what you can lose.
  - High Speechcraft and Personality help a little, and winning someone over
    trains Speechcraft.
  - Prices, services and whether they will follow or meet you all go by the
    new value. Somebody who comes to hate you may attack, as always.
  - In .env: DISPOSITION_STRENGTH (1 is normal, 2 doubles it, 0 turns it off)
    and DISPOSITION_DAILY_MAX (20).

--------------------------------------------------------------------------------
GIVING AND TRADING
--------------------------------------------------------------------------------
  Offer an NPC something, ask for something, or haggle in chat ("Here, have a
  drink", "I'll buy that dagger for 20 drakes"). When the NPC agrees, buttons
  appear above the chat box: Give, Accept, or Trade (both ways at once), with
  Refuse or Decline beside them. Nothing changes hands until you click.

  - NPCs give from their own pack; you can only give what you carry.
  - Quest items and artifacts can't be taken from you this way.

--------------------------------------------------------------------------------
FOLLOWERS
--------------------------------------------------------------------------------
  Ask an NPC in chat to travel with you ("Will you come with me?"). Whether
  they agree depends on who they are and how much they like you: their
  disposition toward you must be at least 50 (FOLLOWER_DISPOSITION in .env).
  Quest-givers, story-critical NPCs and NPCs with scripts of their own (such
  as other mods' companions) always stay put; ordinary guild members,
  trainers, guards, traders and townsfolk can come along. At most 3 can follow
  you at once (FOLLOWER_MAX).

  - Ask a follower to wait and they stay where they are; ask them to come
    along again and they follow.
  - Tell them to go home and they walk away, then return to their own place
    and routine once you can no longer see them.
  - While they travel with you they cannot die: they get an enormous amount
    of health and blows that would kill them are softened. This is a stand-in
    for the game's "essential" flag, which mods cannot switch on, so lava,
    long falls or drowning might still, rarely, kill one.
  - If you leave a follower behind (Recall, Intervention), they catch up with
    you after a few seconds.

--------------------------------------------------------------------------------
MEETING UP
--------------------------------------------------------------------------------
  Ask an NPC in chat to meet you somewhere at a certain time ("Meet me at the
  Eight Plates tomorrow at noon"). The same NPCs who would follow you will
  agree. When the time comes they really go there and wait for you, about 3
  game hours (MEETUP_WAIT_HOURS in .env).

  - The place can be any named place: a town (they wait in its centre), a
    building in a town (just inside the entrance), a fort, cave, shrine or
    other named site (outside its entrance), or "here" (the spot where you
    are standing when you ask).
  - NPCs now know the date and time, so "tomorrow evening" or "at noon"
    works. A message confirms where and when they will be.
  - If you are with them when it's time to go, they walk off first. If you
    are already at the meeting place, they arrive out of sight and walk up.
  - Once you arrive they stay at least 2 more hours. Ask them to come along
    and they become a follower; say goodbye and they head home.
  - Don't show up and they go home, and they remember that you stood them up.
  - Change the time or place, or call it off, by asking them.
  - While away from home for a meeting they are protected like followers.

--------------------------------------------------------------------------------
OPTIONAL: OTHER AI MODELS THROUGH OPENROUTER (PAID)
--------------------------------------------------------------------------------
  Living Morrowind uses free Google Gemini by default. If you want a different
  or stronger model, you can use OpenRouter (https://openrouter.ai) instead.
  OpenRouter is NOT free: you buy credits and pay for every reply, at the
  price of the model you pick. Check its price before choosing.

  1. Make an account at https://openrouter.ai, add credits, and create a key
     at https://openrouter.ai/keys (it starts with sk-or-).
  2. Pick a model at https://openrouter.ai/models and copy its ID
     (it looks like provider/model-name).
  3. Paste the OpenRouter key on the last line of
     "PASTE YOUR GEMINI API KEY HERE.txt" (the same file as for Gemini) and
     start "Start Living Morrowind.py". It asks once for the model ID.

  Your .env then contains:
      AI_PROVIDER=openrouter
      OPENROUTER_API_KEY=sk-or-...
      OPENROUTER_MODEL=provider/model-name
      OPENROUTER_FALLBACK_MODEL=provider/other-model   (optional backup)
      OPENROUTER_REASONING=none                        (optional, see below)
  "Thinking" models normally reason silently before they answer, which is slow
  and you pay for it. Living Morrowind turns that off (none). Set low, medium
  or high to let the model think first; replies get slower and cost more.
  To go back to free Gemini, change AI_PROVIDER=openrouter to AI_PROVIDER=gemini
  (your Gemini key stays in .env if you had one). Watch your spending at
  https://openrouter.ai/activity.

--------------------------------------------------------------------------------
TROUBLESHOOTING
--------------------------------------------------------------------------------
  "Python 3.10 or newer was not found"
      Install Python from python.org with "Add python.exe to PATH" ticked.
  Double-clicking Start Living Morrowind.py opens a text editor
      Right-click it, Open with, Choose another app, pick Python, and tick
      "Always use this app".
  NPC replies time out after 25s
      The daemon window must be open. Check it for errors (bad API key, quota).
      The full log is daemon_debug.log in this folder.
  Daemon says "No openmw.log found yet"
      Normal before the game's first launch; it attaches automatically.
  NPCs never answer on a manual install (for example: game and mod on D:,
  openmw.log on C:)
      Living Morrowind talks to the game through OpenMW's log file,
      openmw.log. It looks for it in Documents\My Games\OpenMW (and in MO2's
      folders), on whatever drive that is. When it starts, its window shows
      "Detected active OpenMW log: <path>". If it says no log was found even
      after you've played, or shows a different openmw.log from the one the
      game writes, tell it where the log is. No junction or copying is needed:
        1. Find the openmw.log the game updates each time you play. On
           Windows it is usually
             C:\Users\<you>\Documents\My Games\OpenMW\openmw.log
           and openmw.cfg is in the same folder.
        2. Open .env in the Living Morrowind folder with Notepad (Start Living Morrowind.py
           creates it the first time it runs) and add two lines, using your
           own paths with forward slashes:
             OPENMW_LOG=C:/Users/<you>/Documents/My Games/OpenMW/openmw.log
             OPENMW_CFG=C:/Users/<you>/Documents/My Games/OpenMW/openmw.cfg
        3. Save, close the Living Morrowind window, and run Start Living Morrowind.py again.
           The window should now show that path.
      Also make sure only one copy of Living Morrowind is in OpenMW's data
      folders, and that it is the folder you run Start Living Morrowind.py from.
  Wrong landmass detected
      Delete landmass_map.json and restart the daemon to rebuild it. Regions the
      builder reports as "not in landmass.REGION_LANDMASS" can be added to
      landmass.py.
  Change your API key
      Paste the new key into "PASTE YOUR GEMINI API KEY HERE.txt" and restart
      Start Living Morrowind.py.

--------------------------------------------------------------------------------
MANUAL INSTALL (no MO2)
--------------------------------------------------------------------------------
  1. Extract the archive to a folder of its own, e.g. C:\Games\Living Morrowind
     (keep everything together: the daemon must stay next to "scripts").
  2. Add that folder to OpenMW, either way:
       - OpenMW Launcher -> Data Files -> add the folder as a data directory,
         then tick living_morrowind.omwscripts and living_morrowind_chat.esp
         in the content list, or
       - edit openmw.cfg and add these lines:
             data="C:/Games/Living Morrowind"
             content=living_morrowind_chat.esp
             content=living_morrowind.omwscripts
  3. Paste your key into "PASTE YOUR GEMINI API KEY HERE.txt", double-click
     "Start Living Morrowind.py" in that folder, then start OpenMW normally.

  Extracting straight into Morrowind's "Data Files" folder also works, but it
  scatters the daemon files among your game data; a separate folder is tidier.
  You still need to tick living_morrowind.omwscripts and living_morrowind_chat.esp.

  Without MO2, the daemon reads openmw.cfg and openmw.log from OpenMW's standard
  config folder:
      Windows   Documents\My Games\OpenMW   (including OneDrive Documents)
      Linux     ~/.config/openmw   (Flatpak: ~/.var/app/org.openmw.OpenMW/config/openmw)
      macOS     ~/Library/Preferences/openmw
  If yours are elsewhere, set OPENMW_CFG= and OPENMW_LOG= in .env.
  Other mod managers (Vortex etc.) work the same way as long as the mod ends up
  as an OpenMW data folder.

--------------------------------------------------------------------------------
LINUX AND macOS (untested)
--------------------------------------------------------------------------------
    1. Install the mod as above (add the folder as an OpenMW data directory).
    2. Paste your key into "PASTE YOUR GEMINI API KEY HERE.txt".
    3. Open a terminal in the mod folder and run:
           python3 "Start Living Morrowind.py"
  Python 3.10+ is required. This should work but has not been tested on these
  systems yet; please report problems on GitHub.

--------------------------------------------------------------------------------
CREDITS
--------------------------------------------------------------------------------
  BooskTheBold - author of Sentient Morrowind, the original mod this is built
                 on (AI daemon, OpenMW Lua scripts, dialogue UI, memory system,
                 prompt design). Released with open permissions; please support
                 the original: https://www.nexusmods.com/morrowind/mods/60221
  MVXK21       - Living Morrowind changes: landmass awareness, MO2 packaging,
                 fixes.  https://github.com/MVXK21/Living-Morrowind
  UESP         - The lore library (the lore folder) is adapted from the
                 Unofficial Elder Scrolls Pages, https://en.uesp.net, in our own
                 words, under CC BY-SA 2.5 (see lore/README.md).
================================================================================
