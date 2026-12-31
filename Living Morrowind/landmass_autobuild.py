"""
Keeps landmass_map.json in sync with the player's load order.

Started by the daemon in a background thread. It builds the map the first time,
then rebuilds it whenever the active openmw.cfg changes (for example after you
add a landmass mod in MO2 and launch the game). Until a map exists, landmass.py
uses its built-in region and town tables, so nothing waits on this.
"""

import importlib.util
import json
import os
import threading
import time

import cyrodiil_world
import landmass
import paths

MAP_PATH = os.path.join(paths.MOD_ROOT, landmass.MAP_FILENAME)
CHECK_INTERVAL = 30.0
_started = False


def _load_builder():
    path = os.path.join(paths.MOD_ROOT, "tools", "build_landmass_map.py")
    spec = importlib.util.spec_from_file_location("build_landmass_map", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _current_signature():
    try:
        with open(MAP_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return (data.get("source_cfg"), data.get("source_cfg_mtime"), data.get("source_cfg_size"))
    except Exception:
        return None


def needs_build(cfg):
    if not cfg or not os.path.isfile(cfg):
        return False
    st = os.stat(cfg)
    want = (os.path.abspath(cfg), st.st_mtime, st.st_size)
    # A map that knows no plugins (built from an empty cfg) is never good enough, and
    # maps from before 1.3.0 lack the quest-giver list the follower system needs
    # (or have the first, too-broad version of it).
    return _current_signature() != want or _map_plugin_count() == 0 or not _map_has("quest_givers") or _cyrodiil_stale(cfg)


_no_cyrodiil_in = None    # cfg signature whose load order has no Cyrodiil mod


def _cyrodiil_stale(cfg):
    """True if the load order has the "Cyrodiil for OpenMW" mod and the map doesn't know it, or
    knows another version of it (converting again changes the world, not openmw.cfg)."""
    global _no_cyrodiil_in
    try:
        with open(MAP_PATH, "r", encoding="utf-8") as f:
            data = json.load(f).get("cyrodiil_world")
    except Exception:
        return False
    if data and cyrodiil_world.up_to_date(data):
        return False
    st = os.stat(cfg)
    signature = (os.path.abspath(cfg), st.st_mtime, st.st_size)
    if _no_cyrodiil_in == signature:
        return False
    builder = _load_builder()
    dirs, content = builder.parse_cfg(cfg)
    if not any(c.lower() == cyrodiil_world.FILE.lower() for c in content) or \
            cyrodiil_world.FILE.lower() not in builder.index_data_dirs(dirs):
        _no_cyrodiil_in = signature      # remember, so this isn't looked up every 30 seconds
        return False
    return True


def _map_plugin_count():
    try:
        with open(MAP_PATH, "r", encoding="utf-8") as f:
            return int(json.load(f).get("plugins_parsed") or 0)
    except Exception:
        return 0


_kept_for = None   # cfg signature we already decided to leave alone


QUEST_RULE = 2   # tools/build_landmass_map.py: quest_givers = NPCs whose lines start a quest


def _map_has(key):
    """True if the map has this key; for quest_givers, built with the current rule."""
    try:
        with open(MAP_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if key == "quest_givers":
            return data.get("quest_rule") == QUEST_RULE and key in data
        return key in data
    except Exception:
        return False


def sync(cfg):
    """Build or rebuild the map for this cfg if needed. Returns what it did:
    'built', 'built-mo2', 'kept', 'waiting' or 'current'.

    OpenMW Player rewrites the profile's openmw.cfg whenever MO2 refreshes, and it
    sometimes saves it with an empty content= list (Nov 29, 2026: Morrowind
    Modernized). A map built from that would know no plugins at all, so:
    - an empty cfg never replaces a map that has plugins;
    - with no good map yet, the MO2 profile's own loadorder.txt is used;
    - when the cfg gets its real list again, the map is rebuilt from it."""
    global _kept_for
    if not needs_build(cfg):
        return "current"
    builder = _load_builder()
    _, content = builder.parse_cfg(cfg)
    if content:
        print(f"[LANDMASS] Building landmass map from load order: {cfg}")
        build_now(cfg)
        _kept_for = None
        return "built"
    signature = (os.path.abspath(cfg), os.stat(cfg).st_mtime, os.stat(cfg).st_size)
    if _map_plugin_count() > 0 and _map_has("quest_givers"):
        if _kept_for != signature:
            print("[LANDMASS] openmw.cfg has no plugin list right now (MO2 / OpenMW Player rewrites it); "
                  "keeping the existing landmass map.")
            _kept_for = signature
        return "kept"
    order = builder.mo2_load_order(cfg)
    if order:
        print(f"[LANDMASS] openmw.cfg has no plugin list; building the landmass map from MO2's loadorder.txt instead.")
        build_now(cfg, content=order, content_source="MO2 loadorder.txt")
        _kept_for = None
        return "built-mo2"
    if _kept_for != signature:
        print("[LANDMASS] openmw.cfg has no plugin list yet; using built-in landmass tables until it does.")
        _kept_for = signature
    return "waiting"


def build_now(cfg, content=None, content_source="openmw.cfg"):
    builder = _load_builder()
    skipped = []

    def log(msg):
        if msg.startswith("  [skip]"):
            skipped.append(msg)
            return
        print(f"[LANDMASS] {msg}")

    t0 = time.time()
    builder.build(cfg, MAP_PATH, log=log, content=content, content_source=content_source)
    if skipped:
        print(f"[LANDMASS] {len(skipped)} plugins in the load order were not found on disk and were skipped.")
    print(f"[LANDMASS] Landmass map ready ({time.time() - t0:.1f}s).")


def _worker():
    announced_missing = False
    while True:
        try:
            cfg = paths.find_openmw_cfg()
            if not cfg:
                if not announced_missing:
                    print("[LANDMASS] No openmw.cfg found yet; using built-in landmass tables. "
                          "Set OPENMW_CFG in .env if your setup is unusual.")
                    announced_missing = True
            else:
                sync(cfg)
        except Exception as e:
            print(f"[LANDMASS] Map build failed: {e}")
        time.sleep(CHECK_INTERVAL)


def start_background():
    global _started
    if _started:
        return
    _started = True
    threading.Thread(target=_worker, name="landmass-map", daemon=True).start()
