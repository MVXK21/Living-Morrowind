"""Living Morrowind: starts the AI daemon. Based on Sentient Morrowind by BooskTheBold.

Double-click this before (or while) you play OpenMW, and leave its window open.
Closing the window stops Living Morrowind's AI.

Your Google Gemini API key goes on the last line of
"PASTE YOUR GEMINI API KEY HERE.txt". The first start copies it into this
folder's private .env file, so updating the mod never loses it. If neither file
has a key, this window asks for one. An OpenRouter key (starts with sk-or-)
works too: this window then asks which OpenRouter model to use.

Needs Python 3.10 or newer from python.org. Nothing else is downloaded.
"""

import os
import runpy
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
KEY_FILE = os.path.join(HERE, "PASTE YOUR GEMINI API KEY HERE.txt")
ENV_FILE = os.path.join(HERE, ".env")
DAEMON = os.path.join(HERE, "main.py")
PLACEHOLDERS = {"", "PASTE_YOUR_KEY_ON_THIS_LINE", "YOUR_GEMINI_API_KEY_HERE", "YOUR_API_KEY_HERE"}


def say(text=""):
    print(text, flush=True)


def pause():
    try:
        input("\nPress Enter to close this window.")
    except (EOFError, KeyboardInterrupt):
        pass


def looks_like_key(value):
    value = (value or "").strip()
    return value not in PLACEHOLDERS and " " not in value and len(value) >= 20


def key_from_text_file():
    try:
        with open(KEY_FILE, "r", encoding="utf-8-sig") as f:
            lines = [line.strip() for line in f if line.strip()]
    except OSError:
        return None
    if lines and looks_like_key(lines[-1]):
        return lines[-1]
    return None


def read_env_lines():
    try:
        with open(ENV_FILE, "r", encoding="utf-8-sig") as f:
            return f.read().splitlines()
    except OSError:
        return []


def env_value(name):
    for line in read_env_lines():
        stripped = line.strip()
        if stripped.startswith(name + "="):
            return stripped.split("=", 1)[1].strip().strip('"')
    return ""


def set_env_values(values):
    """Write NAME=value lines to .env, replacing old ones and keeping every other line."""
    names = set(values)
    lines = [line for line in read_env_lines() if line.strip().split("=", 1)[0].strip() not in names]
    lines = [name + "=" + value for name, value in values.items()] + lines
    with open(ENV_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def is_openrouter_key(key):
    return key.startswith("sk-or-")


def active_key():
    if env_value("AI_PROVIDER").lower() == "openrouter":
        value = env_value("OPENROUTER_API_KEY")
    else:
        value = env_value("GEMINI_API_KEY")
    return value if looks_like_key(value) else None


def stored_key_of_same_kind(key):
    return env_value("OPENROUTER_API_KEY" if is_openrouter_key(key) else "GEMINI_API_KEY")


def save_key(key):
    if is_openrouter_key(key):
        set_env_values({"AI_PROVIDER": "openrouter", "OPENROUTER_API_KEY": key})
    else:
        set_env_values({"AI_PROVIDER": "gemini", "GEMINI_API_KEY": key})


def ensure_openrouter_model():
    if env_value("AI_PROVIDER").lower() != "openrouter" or env_value("OPENROUTER_MODEL"):
        return True
    say("You are using an OpenRouter key. OpenRouter is paid per reply.")
    say("Pick a model at https://openrouter.ai/models and copy its ID (it looks like provider/model-name).")
    try:
        typed = input("Paste the model ID here and press Enter: ").strip().strip('"')
    except (EOFError, KeyboardInterrupt):
        typed = ""
    if not typed or " " in typed:
        say("No model entered. Double-click Start Living Morrowind.py again when you have chosen one.")
        return False
    set_env_values({"OPENROUTER_MODEL": typed})
    say("Saved. To change it later, edit OPENROUTER_MODEL in the .env file in this folder.")
    say()
    return True


def ensure_key():
    pasted = key_from_text_file()
    # Only a key that is new for its service switches services, so a player who set
    # AI_PROVIDER back to gemini in .env is not switched again by the old key file.
    if pasted and pasted != stored_key_of_same_kind(pasted):
        save_key(pasted)
        say("Saved your API key. It stays on this PC and is kept when you update the mod.")
    if active_key():
        return ensure_openrouter_model()

    say("Living Morrowind needs a free Google Gemini API key.")
    say("Get one at https://aistudio.google.com/ and choose \"Get API key\".")
    say("(An OpenRouter key from https://openrouter.ai/keys also works, for paid models.)")
    say("You can also paste it into \"PASTE YOUR GEMINI API KEY HERE.txt\" in this folder.")
    say()
    try:
        typed = input("Paste your key here and press Enter: ").strip().strip('"')
    except (EOFError, KeyboardInterrupt):
        typed = ""
    if not looks_like_key(typed):
        say("No key entered. Add your key, then double-click Start Living Morrowind.py again.")
        return False
    save_key(typed)
    say("Saved your API key.")
    say()
    return ensure_openrouter_model()


def main():
    if sys.version_info < (3, 10):
        say("Living Morrowind needs Python 3.10 or newer. This is Python "
            + ".".join(str(n) for n in sys.version_info[:3]) + ".")
        say("Install a newer Python from https://www.python.org/downloads/ and try again.")
        pause()
        return 1
    if not os.path.isfile(DAEMON):
        say("main.py is missing. Keep this file in the Living Morrowind mod folder.")
        pause()
        return 1
    try:
        if not ensure_key():
            pause()
            return 1
    except OSError as err:
        say("Could not save your API key: " + str(err))
        pause()
        return 1

    os.chdir(HERE)
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    sys.argv = [DAEMON]
    code = 0
    try:
        runpy.run_path(DAEMON, run_name="__main__")
    except SystemExit as stop:
        code = stop.code if isinstance(stop.code, int) else 1
    except KeyboardInterrupt:
        code = 0
    except Exception:
        traceback.print_exc()
        code = 1
    say()
    say("The Living Morrowind daemon has stopped.")
    pause()
    return code


if __name__ == "__main__":
    sys.exit(main())
