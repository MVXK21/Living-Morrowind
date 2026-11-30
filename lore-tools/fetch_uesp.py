"""Downloads UESP pages for the lore library (docs/lore-plan.md).

The pages are research material only: lore entries are written from them in
our own words (CC BY-SA 2.5, credited in each lore file). They are cached in
lore-tools/cache/, which is not committed. Modelled on Living Cyrodiil's
tools/fetch_uesp.py.

Usage (from the repository root):
    py -3 lore-tools/fetch_uesp.py "Lore:Balmora" "Lore:Vivec (city)"
    ... --intro          only each page's opening section (fetched 20 at a time)
    ... --show 1500      print up to this many characters of each page
    ... --list PAGE      print the Lore:/Morrowind: pages that PAGE links to

Requests go one at a time with a pause between them, as UESP asks of bots.
"""

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://en.uesp.net/w/api.php"
CACHE = Path(__file__).resolve().parent / "cache"
AGENT = "LivingMorrowind-lore-builder/0.1 (OpenMW mod; lore research, cached, one request at a time)"
PAUSE = 1.5      # seconds between requests
BATCH = 20       # titles per request for intro extracts


def _get(params):
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json", "formatversion": "2"})
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    time.sleep(PAUSE)
    return data


def _file(title, intro):
    name = re.sub(r'[\\/:*?"<>|]', "_", title)
    return CACHE / f"{name}{'.intro' if intro else ''}.txt"


def _save(title, intro, text):
    CACHE.mkdir(parents=True, exist_ok=True)
    _file(title, intro).write_text(f"# {title} (fetched {time.strftime('%Y-%m-%d')})\n{text}", encoding="utf-8")


def fetch_many(titles, intro=False, refresh=False):
    """{title: text} for each title (cached). Follows redirects. "" if a page doesn't exist."""
    out = {}
    todo = []
    for t in titles:
        path = _file(t, intro)
        if path.is_file() and not refresh:
            out[t] = path.read_text(encoding="utf-8")
        else:
            todo.append(t)
    step = BATCH if intro else 1
    for i in range(0, len(todo), step):
        chunk = todo[i:i + step]
        params = {"action": "query", "prop": "extracts", "explaintext": 1, "titles": "|".join(chunk),
                  "redirects": 1, "exlimit": len(chunk)}
        if intro:
            params["exintro"] = 1
        data = _get(params)
        query = data.get("query", {})
        # Map each requested title through normalisation and redirects to the page it landed on.
        landed = {t: t for t in chunk}
        for key in ("normalized", "redirects"):
            for m in query.get(key, []):
                for t, cur in landed.items():
                    if cur == m.get("from"):
                        landed[t] = m.get("to")
        pages = {p.get("title"): p for p in query.get("pages", [])}
        for t in chunk:
            p = pages.get(landed[t], {})
            text = "" if p.get("missing") else p.get("extract", "")
            _save(t, intro, text)
            out[t] = _file(t, intro).read_text(encoding="utf-8")
    return out


def links(title):
    out, cont = [], {}
    while True:
        data = _get({"action": "query", "prop": "links", "titles": title, "pllimit": "max", "redirects": 1, **cont})
        for page in data.get("query", {}).get("pages", []):
            out += [l["title"] for l in page.get("links", []) if l["title"].startswith(("Morrowind:", "Lore:", "Tribunal:", "Bloodmoon:"))]
        if "continue" not in data:
            return out
        cont = data["continue"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("titles", nargs="*")
    ap.add_argument("--intro", action="store_true")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--list", metavar="PAGE")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if args.list:
        print("\n".join(links(args.list)))
        return 0
    texts = fetch_many(args.titles, args.intro, args.refresh)
    for t in args.titles:
        text = texts[t]
        body = text.split("\n", 1)[1] if "\n" in text else ""
        if args.show:
            body = re.sub(r"\n{2,}", "\n", body)
            print(f"===== {t} ({len(body)} chars)\n{body[:args.show] if body else '(missing)'}")
        else:
            print(f"{t}: {len(body)} chars")
    return 0


if __name__ == "__main__":
    sys.exit(main())
