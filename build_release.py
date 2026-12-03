"""
Package the "Living Morrowind" mod folder into an MO2-installable archive.

    python build_release.py 1.3.0           -> dist/Living Morrowind 1.3.0.zip        (GitHub edition)
    python build_release.py 1.3.0 --nexus   -> dist/Living Morrowind 1.3.0 Nexus.zip  (Nexus edition)

The archive root is the mod's data root (living_morrowind.omwscripts, scripts/,
the daemon files), which is what MO2 expects. Per-user runtime files are left out:
API key (.env), saves/memories (worlds/), logs, caches and the generated
landmass map (rebuilt automatically from each player's load order).

Both editions hold the same mod. They differ only in how the daemon is started:

* GitHub edition: "Launch Living Morrowind.bat", which asks for the API key.
* Nexus edition: Nexus Mods' automatic scan flags script and program launchers,
  so it ships "Start Living Morrowind.py" and "PASTE YOUR GEMINI API KEY HERE.txt"
  instead, with README-nexus.txt as its README.txt. The build refuses
  .bat/.cmd/.ps1/.exe/.vbs/.dll/.js/.msi files and a key file holding a real key.
"""

import fnmatch
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.join(HERE, "Living Morrowind")
ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
NEXUS = "--nexus" in sys.argv[1:]
VERSION = ARGS[0] if ARGS else "1.3.0"

EXCLUDE_DIRS = {"__pycache__", "worlds", ".legacy_bak", ".corrupted_bak"}
EXCLUDE_FILES = [".env", ".env.txt", "daemon_debug.log", "daemon_debug.log.old", "openmw.log",
                 "landmass_map.json", "landmass_map.json.tmp", "*.pyc", "*.omwscripts.esp",
                 "ai_request.json"]

LAUNCHER_PY = "Start Living Morrowind.py"
KEY_FILE = "PASTE YOUR GEMINI API KEY HERE.txt"
PLACEHOLDER = "PASTE_YOUR_KEY_ON_THIS_LINE"
NEXUS_README = "README-nexus.txt"
GITHUB_ONLY = {"Launch Living Morrowind.bat"}
NEXUS_ONLY = {LAUNCHER_PY, KEY_FILE, NEXUS_README}
BLOCKED_EXTENSIONS = (".bat", ".cmd", ".ps1", ".psm1", ".exe", ".vbs", ".dll", ".js", ".msi", ".com", ".scr")


def excluded(rel):
    name = os.path.basename(rel)
    if any(fnmatch.fnmatch(name.lower(), pat.lower()) for pat in EXCLUDE_FILES):
        return True
    top_level = os.path.dirname(rel) == ""
    if top_level and name in (GITHUB_ONLY if NEXUS else NEXUS_ONLY):
        return True
    if top_level and NEXUS and name == "README.txt":
        return True  # replaced by README-nexus.txt
    return False


def archive_name(rel):
    if NEXUS and rel == NEXUS_README:
        return "README.txt"
    return rel


def collect():
    files = []
    for root, dirs, names in os.walk(MOD):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        for name in names:
            rel = os.path.relpath(os.path.join(root, name), MOD)
            if not excluded(rel):
                files.append(rel)
    return sorted(files)


def check_nexus(files):
    blocked = [rel for rel in files if rel.lower().endswith(BLOCKED_EXTENSIONS)]
    if blocked:
        sys.exit("Refusing to build: script or program files would fail the Nexus scan:\n  " + "\n  ".join(blocked))
    for required in (LAUNCHER_PY, KEY_FILE, NEXUS_README):
        if required not in files:
            sys.exit(f"Refusing to build: the Nexus edition needs {required}.")
    with open(os.path.join(MOD, KEY_FILE), encoding="utf-8") as f:
        lines = [line.strip() for line in f if line.strip()]
    if not lines or lines[-1] != PLACEHOLDER:
        sys.exit(f"Refusing to build: {KEY_FILE} must end with {PLACEHOLDER}, not a real key.")


def main():
    files = collect()
    if NEXUS:
        check_nexus(files)
    os.makedirs(os.path.join(HERE, "dist"), exist_ok=True)
    out = os.path.join(HERE, "dist", f"Living Morrowind {VERSION}{' Nexus' if NEXUS else ''}.zip")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in files:
            z.write(os.path.join(MOD, rel), archive_name(rel))
    print(f"Wrote {out} ({len(files)} files, {'Nexus' if NEXUS else 'GitHub'} edition)")


if __name__ == "__main__":
    main()
