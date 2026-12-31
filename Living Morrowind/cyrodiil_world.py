"""Living Morrowind: support for "Cyrodiil for OpenMW" (CyrodiilWorld.esm).

That mod adds all of Cyrodiil as land in Oblivion's file format. OpenMW gives such
cells no region, countryside cells no name, and keeps them in a world of their own,
so the ordinary landmass map cannot describe them. This module

  * reads CyrodiilWorld.esm once, when the landmass map is built: cities, interiors,
    map markers, and the exact spots where people arrive through doors (`scan`);
  * tells where the player is: region, town, nearest landmark (`resolve`);
  * finds meeting places there (`find_place`), each with a spot known to be safe;
  * knows where the mod's people come from (`take_home`).

Everything stays switched off unless the game reports a cell of that world.
Nothing from the Cyrodiil mod or from Oblivion is included here.
"""

import math
import os
import re
import statistics
import struct
import zlib

import landmass

FILE = "CyrodiilWorld.esm"
RULE = 2            # raise when scan() changes, so older maps are rebuilt
CELL = 4096
TAMRIEL = 0x3C      # the open country, since Cyrodiil 0.7 with every city in it; before, each city was a world of its own
NEAR = 12000        # a landmark within this distance is worth naming

# ── the country, by region ──────────────────────────────────────────────────
# Letters as in the Cyrodiil mod's own weather map (scripts/cyrodiil/regions.lua).
# Setting: 3E 427 and the first Pocket Guide to the Empire: jungle, rivers, a rich and
# mystical east (Nibenay) and a plain and soldierly west (Colovia).

EAST, WEST, NORTH = "Nibenay", "Colovia", "the north"

_BASE = {
    "name": "Cyrodiil",
    "full_name": "Cyrodiil, the Imperial heartland",
    "province": "Cyrodiil",
    "vvardenfell_lies": "far to the north-east, beyond the Velothi Mountains and the Inner Sea",
    "fears": "bandits on the roads, goblins, necromancers and cultists in old forts and Ayleid ruins, and what walks in the jungle after dark",
    "powers": "the Emperor and the Elder Council in the Imperial City, the counts in their castles, the Imperial Legion, the Fighters and Mages Guilds, the temples and the cults",
    "not_here": [
        "ash storms or volcanic ash", "the Blight", "Red Mountain nearby", "the Ghostfence",
        "silt striders", "Great House politics as local affairs", "cliff racers", "the Tribunal as the local faith",
        "Dunmer calling locals 'Outlanders' (here the Dunmer are the outlanders)",
    ],
}

_EAST_FAITH = ("the old ancestors and the many Nibenese cults, above all the Cult of the Ancestor Moth, beside the Divines "
               "and Tiber Septim; nobody minds which you choose, or how many")
_WEST_FAITH = "the Divines, kept plainly and faithfully as the forebears kept them; the cults of the east are thought odd but harmless"
_EAST_DRINK = "Colovian wine from the west, Cyrodiilic brandy, ale, or Sujamma brought over from Morrowind"
_EAST_FOLK = ("Nibenese people are used to strangers: merchants, pilgrims, Khajiit, Argonians and Dunmer come up and down the rivers. "
              "They think the Colovians of the west brave and a little drab.")
_WEST_FOLK = ("Colovians are plain-spoken, self-reliant and loyal to one another. They judge strangers by their word and their work, "
              "and think the Nibenese of the east clever and overdressed.")

AREAS = {
    "n": {
        "region": "the Nibenay Valley", "side": EAST,
        "summary": "The Nibenay is the warm valley of the River Niben and the old heart of Cyrodiil. The rivers are its roads: rice stands in the "
                   "flooded fields, silk is made in the workshops, and beyond the cleared banks the jungle goes on without end. Its people love colour, "
                   "tattoos, long ceremonies and their countless cults.",
        "climate": "hot and humid, with mist in the mornings, sudden heavy rain and thunder, and floods after the wet season; never volcanic ash",
        "fauna": "jungle tigers, crocodiles, river newts, monkeys, bright birds, mudcrabs, slaughterfish and wolves, and the small grey ancestor moths; river dragons bathe in the Niben",
        "flora": "palms, ferns, bamboo, hanging vines, rice in the wet fields and orchids",
        "travel": "rice boats, ferries and river ships; the paths on land have to be cut free of the jungle every year",
    },
    "b": {
        "region": "Blackwood", "side": EAST,
        "summary": "Blackwood is the hot, drowned forest of the far south, where the Niben runs into Topal Bay between Elsweyr and Black Marsh. "
                   "It looks like land until you step on it. Argonians know the paths, Khajiit traders come over the border, and hunters go in for newt scales.",
        "climate": "very hot and wet, with fog, long rains and thunderstorms; nothing ever quite dries, and there is never volcanic ash",
        "fauna": "crocodiles, river newts, snakes, mudcrabs, slaughterfish, jungle tigers and clouds of insects",
        "flora": "mangroves, swamp cypress, palms, ferns, reeds and creepers",
        "travel": "boats on the Niben, sea-going ships in Topal Bay, and guides who know the marsh paths",
    },
    "h": {
        "region": "the Heartlands", "side": EAST,
        "summary": "The Heartlands lie around Lake Rumare in the middle of Cyrodiil, where the rivers of Nibenay meet and the Imperial City rises from its "
                   "islands around the tower of the Palace. Farms, old forts and Ayleid ruins stand along the shore, and the Great Forest closes the west.",
        "climate": "warm and humid, with bright mornings, mist on the lake and frequent rain; never volcanic ash",
        "fauna": "deer, wolves, boars, jungle tigers in the deep woods, mudcrabs and slaughterfish in the lake, and ancestor moths in the trees",
        "flora": "tall jungle trees, palms by the water, ferns, rice and grain fields, and flowering creepers",
        "travel": "ferries and river ships on Lake Rumare, the ring road around it, and the great roads that start there",
    },
    "v": {
        "region": "the foothills of the Velothi Mountains, which some maps call the Valus", "side": EAST,
        "summary": "This is the green eastern edge of Cyrodiil, below the mountains that part it from Morrowind. The jungle climbs into the foothills, "
                   "clear streams come down to Lake Rumare, and the old road goes up under a tunnel of leaves to the border. Many Dunmer have settled here.",
        "climate": "warm below and cool above, with mist, clear streams and mountain rain; never volcanic ash on this side",
        "fauna": "deer, wolves, bears in the heights, boars and jungle cats",
        "flora": "palms and broad-leaved trees in the valley, pines above, ferns and garden flowers",
        "travel": "the road west to the Imperial City and the canopy road over the mountains to Morrowind",
    },
    "g": {
        "region": "the Gold Coast", "side": WEST,
        "summary": "The Gold Coast is the dry, sunny shore of the Abecean Sea in the far west, with the harbour of Anvil at the end of the Gold Road and the "
                   "plateau of Kvatch inland. Half the year it rains; in the dry half the hills burn, and people watch the wind.",
        "climate": "warm sea air, dry and golden in summer when the hills catch fire, wet in winter; never volcanic ash",
        "fauna": "gulls, mudcrabs, slaughterfish, boars, wolves, rats, goblins and mountain lions in the hills",
        "flora": "dry grass, scattered palms and oaks, olives, vines, lavender and sea flowers",
        "travel": "ships from Anvil, and the Gold Road east past Kvatch to Skingrad",
    },
    "w": {
        "region": "the West Weald", "side": WEST,
        "summary": "The West Weald is the wine country of the south-west: open hills of vineyards and orchards around Skingrad, with the Gold Road running "
                   "through them and forest on every side.",
        "climate": "mild and sunny, with warm evenings, morning mist and easy rain; never volcanic ash",
        "fauna": "deer, boars, wolves, sheep on the hills and mountain lions",
        "flora": "vines, tomatoes, orchards, oaks, wheat and wild flowers",
        "travel": "the Gold Road, east to the Imperial City and west past Kvatch to Anvil",
    },
    "c": {
        "region": "the Colovian Highlands", "side": WEST,
        "summary": "The Colovian Highlands are hard, handsome hill country in the west, between the Great Forest and the border of Hammerfell. Chorrol is its "
                   "town. Grey forts stand on the ridges, and the farms send as many soldiers to the Legion as they do sheep to market.",
        "climate": "cool and changeable, with wind, low cloud, rain and cold nights; never volcanic ash",
        "fauna": "wolves, bears, mountain lions, deer, boars and sheep",
        "flora": "oak and pine, heather, rough grass and mountain herbs",
        "travel": "stony roads between the forts, the road east to the Imperial City and the mountain road north to Bruma",
    },
    "j": {
        "region": "the Jerall Mountains", "side": NORTH,
        "summary": "The Jerall Mountains are the high, snowbound north of Cyrodiil, on the border of Skyrim. This is where the jungle gives up. Bruma is the only "
                   "city, built of stone and timber by people who are mostly Nords or have a Nord somewhere in the family.",
        "climate": "cold, with snow for much of the year, sharp winds, blizzards in the passes and short bright summers; never volcanic ash",
        "fauna": "wolves, bears, deer, mountain lions, and trolls and worse in the high passes",
        "flora": "snowy pines, juniper, mountain flowers and moss",
        "travel": "the steep road south to the Imperial City, the mountain road to Chorrol, and passes into Skyrim that are often closed by snow",
        "religion": "the Divines, with a warm place for Tiber Septim, whom the Nords call Ysmir, and the old Nord ways beside them",
        "drink": "mead, ale, and Skingrad wine when a cart gets through",
        "foreigners": "The people of Bruma are hardy and blunt, more like Skyrim than the lowlands. They are friendly to anyone who does not complain about the cold.",
    },
}
for _a in AREAS.values():
    if _a["side"] == EAST:
        _a.setdefault("religion", _EAST_FAITH)
        _a.setdefault("drink", _EAST_DRINK)
        _a.setdefault("foreigners", _EAST_FOLK)
    elif _a["side"] == WEST:
        _a.setdefault("religion", _WEST_FAITH)
        _a.setdefault("drink", "Skingrad and Gold Coast wine, brandy or ale")
        _a.setdefault("foreigners", _WEST_FOLK)

# When the region is not known (the map is still being built, or a place off the map).
_ANYWHERE = {
    "region": "", "side": "",
    "summary": "Cyrodiil is the largest land in Tamriel and the heart of the Empire. The east, Nibenay, is a warm country of rivers, rice, silk and endless jungle; "
               "the west, Colovia, is hills, forts and forest; the north is snow. The Imperial City stands on Lake Rumare in the middle.",
    "climate": "warm and humid in the jungle, dry on the western coast, snowy in the northern mountains; never volcanic ash",
    "fauna": "jungle tigers, crocodiles and river newts in the east, wolves, bears, deer and boars in the west and north",
    "flora": "jungle trees, palms and rice in the east, vines, oaks and pines in the west and north",
    "travel": "river ships and ferries in the east, the great roads in the west",
    "religion": "the Divines everywhere, plainly in the west, and among countless cults in the east",
    "drink": "wine, Cyrodiilic brandy or ale",
    "foreigners": "Cyrodiil sees people from every province. Colovians in the west are plain and soldierly, the Nibenese of the east colourful and ceremonious.",
}

# Where the mod's people come from: hidden factions CYP_home_<...>, see `take_home`.
HOMES = {
    "imperialcity": ("Imperial City", "h"), "leyawiin": ("Leyawiin", "b"), "bravil": ("Bravil", "n"),
    "cheydinhal": ("Cheydinhal", "v"), "bruma": ("Bruma", "j"), "chorrol": ("Chorrol", "c"),
    "skingrad": ("Skingrad", "w"), "kvatch": ("Kvatch", "g"), "anvil": ("Anvil", "g"),
    "nibenay": ("the Nibenay countryside", "n"), "colovia": ("the Colovian countryside", "c"),
}
_TOWN_ZONE = {name.lower(): zone for name, zone in HOMES.values()}
# Where "meet me in the Imperial City" is: the district everybody can find.
_MAIN_DISTRICT = "imperial city, market district"
_WATERFRONT = "imperial city waterfront"
_NOT_PLACES = {"a strange door", "a gate to oblivion"}      # markers of quests that don't exist here


def installed():
    """The scanned world from the landmass map, or {} if the Cyrodiil mod isn't there."""
    data = (landmass.load_map() or {}).get("cyrodiil_world")
    return data if isinstance(data, dict) else {}


# ── reading CyrodiilWorld.esm (called by tools/build_landmass_map.py) ───────

def _subrecords(body):
    i, big = 0, None
    while i + 6 <= len(body):
        tag = body[i:i + 4]
        size = struct.unpack_from("<H", body, i + 4)[0]
        i += 6
        if tag == b"XXXX":
            big = struct.unpack_from("<I", body, i)[0]
            i += size
            continue
        if big is not None:
            size, big = big, None
        yield tag, body[i:i + size]
        i += size


def _text(b):
    return (b or b"").split(b"\0", 1)[0].decode("cp1252", "replace").strip()


def is_tes4(path):
    """True for plugins in Oblivion's (or a later) format, which the Morrowind reader can't parse."""
    try:
        with open(path, "rb") as f:
            return f.read(4) == b"TES4"
    except OSError:
        return False


def clean_name(name):
    """'City of Anvil, The Counts Arms' -> 'Anvil, The Counts Arms'."""
    name = re.sub(r"\s+", " ", str(name or "")).strip()
    return re.sub(r"^City of (?=Anvil\b)", "", name)


def _read(path):
    """Worlds, cells, teleport doors and map markers. Only persistent objects are looked at
    (doors that lead somewhere and markers always are), so this takes well under a second."""
    import mmap
    worlds, cells, doors, marks = {}, {}, {}, []
    with open(path, "rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        # (start, end, world, cell); groups in order, so a stack is not needed for the children
        stack = [(0, len(data), None, None)]
        while stack:
            i, end, world, cell = stack.pop()
            while i < end:
                tag = data[i:i + 4]
                size = struct.unpack_from("<I", data, i + 4)[0]
                if tag == b"GRUP":
                    if size < 20:
                        raise ValueError("damaged group")
                    label = data[i + 8:i + 12]
                    kind = struct.unpack_from("<i", data, i + 12)[0]
                    skip = kind in (9, 10) or (kind == 0 and label not in (b"CELL", b"WRLD"))
                    if not skip:
                        num = struct.unpack("<I", label)[0] & 0xFFFFFF
                        stack.append((i + size, end, world, cell))
                        i, end = i + 20, i + size
                        if kind == 1:
                            world = num
                        elif kind in (6, 8):
                            cell = num
                        continue
                    i += size
                    continue
                if tag in (b"WRLD", b"CELL", b"REFR"):
                    flags, num = struct.unpack_from("<II", data, i + 8)
                    num &= 0xFFFFFF
                    body = data[i + 20:i + 20 + size]
                    if flags & 0x40000:
                        body = zlib.decompress(body[4:])
                    if tag == b"REFR":
                        if b"XTEL" in body or b"XMRK" in body:
                            d = dict(_subrecords(body))
                            pos = struct.unpack("<6f", d[b"DATA"][:24]) if len(d.get(b"DATA", b"")) >= 24 else None
                            if pos and len(d.get(b"XTEL", b"")) >= 28:
                                t = struct.unpack("<I6f", d[b"XTEL"][:28])
                                doors[num] = {"world": world, "cell": cell, "pos": pos, "to": t[0] & 0xFFFFFF,
                                              "at": t[1:4], "yaw": t[6]}
                            if pos and b"XMRK" in d and _text(d.get(b"FULL")):
                                hidden = bool(flags & 0x800) or b"XESP" in d
                                marks.append({"world": world, "name": _text(d[b"FULL"]), "x": pos[0], "y": pos[1], "z": pos[2], "hidden": hidden})
                    else:
                        d = {}
                        for t, b in _subrecords(body):
                            d.setdefault(t, b)
                        name = _text(d.get(b"FULL")) or _text(d.get(b"EDID"))
                        if tag == b"WRLD":
                            worlds[num] = clean_name(name)
                        else:
                            inside = bool(d.get(b"DATA", b"\0")[:1] and d[b"DATA"][0] & 1) if b"DATA" in d else False
                            grid = struct.unpack_from("<ii", d[b"XCLC"]) if len(d.get(b"XCLC", b"")) >= 8 else None
                            cells[num] = {"name": name, "inside": inside, "grid": grid, "world": None if inside else world}
                i += 20 + size
    return worlds, cells, doors, marks


def _zones(folder):
    """The Cyrodiil mod's own region map: {'x0', 'y0', 'rows'} or None."""
    path = os.path.join(folder, "scripts", "cyrodiil", "regions.lua")
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        x0 = int(re.search(r"x0\s*=\s*(-?\d+)", text).group(1))
        y0 = int(re.search(r"y0\s*=\s*(-?\d+)", text).group(1))
        rows = re.findall(r"'([a-z]{20,})'", text)
        return {"x0": x0, "y0": y0, "rows": rows} if rows else None
    except (OSError, AttributeError, ValueError):
        return None


def _zone_at(zones, x, y):
    if not zones or x is None or y is None:
        return ""
    col, row = int(math.floor(x / CELL)) - zones["x0"], int(math.floor(y / CELL)) - zones["y0"]
    rows = zones["rows"]
    if 0 <= row < len(rows) and 0 <= col < len(rows[row]):
        return rows[row][col] if rows[row][col] in AREAS else ""
    return ""


def _town_of(world_name, cell_name=""):
    """'Imperial City, Market District' -> 'imperial city'; '' for the countryside."""
    first = (world_name or cell_name).split(",")[0].strip().lower()
    if first.startswith("imperial city"):
        return "imperial city"
    return first if first in _TOWN_ZONE else ""


# The Imperial City's districts lie side by side in the open country, parted by high walls. The
# squares there are named too, but a square can hold pieces of two districts, so the position
# decides: two round islands, the palace in the middle and six equal sectors around it. The same
# figures are in the Cyrodiil mod's crowd.lua and in lm_world.lua.
_IC_X, _IC_Y, _IC_PALACE, _IC_WALL = 28672, 63424, 4450, 9600
_IC_ISLES = ((37952, 47328, 3300, "Arcane University"), (37440, 78592, 3300, "Prison District"))
_IC_SECTORS = ("Arena District", "Market District", "Elven Gardens District", "Talos Plaza District",
               "Temple District", "Arboretum")


def district_at(x, y):
    """'Imperial City, Market District' for a position in the open country, '' outside the city's walls."""
    for ix, iy, radius, name in _IC_ISLES:
        if math.dist((x, y), (ix, iy)) < radius:
            return f"Imperial City, {name}"
    r = math.dist((x, y), (_IC_X, _IC_Y))
    if r > _IC_WALL:
        return ""
    if r < _IC_PALACE:
        return "Imperial City, Green Emperor Way"
    angle = math.degrees(math.atan2(y - _IC_Y, x - _IC_X))
    return "Imperial City, " + _IC_SECTORS[int((angle + 30) % 360 // 60)]


def _city_at(square_name, x, y):
    """The city or district at a position in the open country, or '' (also on the bridges to the Imperial
    City, whose squares carry its name)."""
    name = clean_name(square_name)
    district = district_at(x, y)
    if district or _town_of("", name) == "imperial city":
        return district
    return name if _town_of("", name) else ""


# The Waterfront lies on the lake below the walls, in squares without a name: x and y from, to.
_WATERFRONT_AREA = (12200, 22600, 42600, 50300)


def place_at(square_name, x, y):
    """Where someone in the open country would say they are: a city, a district, the Waterfront, or ''.
    Unlike _city_at, the bridges and stables at the Imperial City's gates count as the city."""
    x0, x1, y0, y1 = _WATERFRONT_AREA
    if x0 <= x <= x1 and y0 <= y <= y1:
        return "Imperial City, Waterfront"
    return _city_at(square_name, x, y) or ("Imperial City" if _town_of("", clean_name(square_name)) else "")


def scan(path):
    """Everything the daemon needs from CyrodiilWorld.esm, ready for landmass_map.json."""
    worlds, cells, doors, marks = _read(path)
    zones = _zones(os.path.dirname(path))
    grid = {(c["world"], c["grid"]): num for num, c in cells.items() if c["grid"] and not c["inside"]}

    def spot(world, cell, at, yaw):
        """[cell number, x, y, z, yaw]: a place where the game itself puts people."""
        if cells.get(cell, {}).get("inside"):
            num = cell
        else:
            num = grid.get((world, (int(math.floor(at[0] / CELL)), int(math.floor(at[1] / CELL)))))
        if num is None:
            return None
        return [f"{num:06x}", round(at[0]), round(at[1]), round(at[2]), round(yaw, 2)]

    def city(world, at):
        """The city or district around an arrival spot; '' in the countryside."""
        if world != TAMRIEL:
            return worlds.get(world, "") if _town_of(worlds.get(world, "")) else ""
        square = grid.get((TAMRIEL, (int(math.floor(at[0] / CELL)), int(math.floor(at[1] / CELL)))))
        return _city_at(cells.get(square, {}).get("name", ""), at[0], at[1])

    entries, exits, links, arrivals, waterfront, in_city = {}, {}, {}, {}, [], {}
    for door in doors.values():
        dest = doors.get(door["to"])
        if not dest:
            continue
        s = spot(dest["world"], dest["cell"], door["at"], door["yaw"])
        if not s:
            continue
        from_inside = cells.get(door["cell"], {}).get("inside", False)
        to_inside = cells.get(dest["cell"], {}).get("inside", False)
        if to_inside:
            # Coming in from outdoors is the main entrance; from another room, second best.
            if not from_inside or dest["cell"] not in entries:
                if dest["cell"] not in entries or entries[dest["cell"]][1]:
                    entries[dest["cell"]] = (s, from_inside)
            if from_inside and door["cell"] != dest["cell"]:
                links.setdefault(door["cell"], set()).add(dest["cell"])
                links.setdefault(dest["cell"], set()).add(door["cell"])
        else:
            arrivals.setdefault(dest["world"], []).append(s)
            where = city(dest["world"], door["at"])
            if where:
                in_city.setdefault(where, []).append(s)
            if from_inside and cells[door["cell"]]["name"].lower().startswith(_WATERFRONT + ","):
                waterfront.append(s)      # the one district that lies in the open country
            if from_inside:
                exits.setdefault(door["cell"], (dest["world"], s))

    # Rooms without a door of their own to the outside belong where their neighbours do.
    todo = list(exits)
    while todo:
        cur = todo.pop(0)
        for nb in sorted(links.get(cur, ())):
            if nb not in exits:
                exits[nb] = exits[cur]
                todo.append(nb)

    interiors = {}
    for num, c in sorted(cells.items()):
        if not c["inside"] or not c["name"]:
            continue
        out = exits.get(num)
        name = clean_name(c["name"])
        key = name.lower()
        town = _town_of("", name)
        if not town and out:
            # "Chorrol Mages Guild", "Castle Bruma Barracks". A mine whose entrance happens to lie in a
            # square of Chorrol doesn't have the town in its name, and isn't in it.
            town = _town_of("", city(out[0], out[1][1:3]))
            if out[0] == TAMRIEL and town not in key:
                town = ""
        zone = _TOWN_ZONE.get(town) or (_zone_at(zones, out[1][1], out[1][2]) if out else "")
        if key in interiors and interiors[key]["in"]:
            continue
        interiors[key] = {"n": name, "c": f"{num:06x}", "t": town, "z": zone,
                          "in": entries[num][0] if num in entries else None, "out": out[1] if out else None}

    # Towns and districts: the arrival spot nearest the middle, and others to walk up from.
    towns = {}
    if waterfront:
        in_city["Imperial City Waterfront"] = waterfront
    for name, spots in in_city.items():
        key = name.lower()
        # The median: castles, docks and stables outside the walls must not pull the middle out there.
        cx, cy = statistics.median(s[1] for s in spots), statistics.median(s[2] for s in spots)
        main = min(spots, key=lambda s: (s[1] - cx) ** 2 + (s[2] - cy) ** 2)

        def away(s):
            return math.dist(s[1:3], main[1:3])
        others = sorted((s for s in spots if 1500 < away(s) < 9000), key=away)
        towns[key] = {"n": name, "spots": [main] + others[::max(1, len(others) // 8)][:8]}
    if _MAIN_DISTRICT in towns:
        towns.setdefault("imperial city", {"n": "Imperial City, Market District", "spots": towns[_MAIN_DISTRICT]["spots"]})

    outdoors = arrivals.get(TAMRIEL, [])
    places = []
    for m in marks:
        if m["world"] != TAMRIEL or m["hidden"] or m["name"].lower() in _NOT_PLACES:
            continue
        near = min(outdoors, key=lambda s: math.dist(s[1:3], (m["x"], m["y"])), default=None)
        if near and math.dist(near[1:3], (m["x"], m["y"])) > 4500:
            near = None
        if not near:      # a camp or a shrine: the marker itself, set down on the ground ("g")
            near = spot(TAMRIEL, None, (m["x"], m["y"], m["z"] + 50), 0)
            near = near + ["g"] if near else None
        places.append([clean_name(m["name"]), round(m["x"]), round(m["y"]), near])

    st = os.stat(path)
    return {"rule": RULE, "path": os.path.abspath(path), "size": st.st_size, "mtime": st.st_mtime, "zones": zones,
            "worlds": {f"{k:06x}": v for k, v in worlds.items()}, "towns": towns, "interiors": interiors, "places": places}


def up_to_date(data):
    """False if the map was built by an older version, or from another copy of the world."""
    if not isinstance(data, dict) or data.get("rule") != RULE:
        return False
    try:
        st = os.stat(data["path"])
        return st.st_size == data.get("size") and st.st_mtime == data.get("mtime")
    except (OSError, KeyError):
        return False


# ── where the player is ─────────────────────────────────────────────────────

def profile_for(zone):
    """A landmass profile (see landmass.LANDMASSES) for one region of Cyrodiil."""
    area = AREAS.get(zone, _ANYWHERE)
    p = dict(_BASE)
    p.update({k: v for k, v in area.items() if k not in ("region", "side")})
    if area["region"]:
        p["full_name"] = f"{area['region']}, Cyrodiil, the Imperial heartland"
    return p


def _nearest(data, x, y):
    best = min(data.get("places") or [], key=lambda p: math.dist((p[1], p[2]), (x, y)), default=None)
    return best[0] if best and math.dist((best[1], best[2]), (x, y)) <= NEAR else ""


def resolve(player, loc):
    """Like landmass.resolve, for a cell of the Cyrodiil mod (loc['cyr'] is set by sent_serialize.lua)."""
    data, cyr = installed(), loc.get("cyr") if isinstance(loc.get("cyr"), dict) else {}
    outside = bool(loc.get("is_exterior"))
    cell = clean_name(loc.get("cell") or "")
    town, zone, near, settlement = "", "", "", ""
    if outside:
        world = clean_name((data.get("worlds") or {}).get(str(cyr.get("world") or "").lower(), ""))
        countryside = str(cyr.get("world") or "").lower() == f"{TAMRIEL:06x}"
        town = _town_of("", cell) if countryside else _town_of(world, cell)
        settlement = (world or cell) if town and not countryside else cell
        x, y = cyr.get("x"), cyr.get("y")
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            zone = _zone_at(data.get("zones"), x, y)
            if countryside:
                cell = settlement = place_at(cell, x, y)
                town = _town_of("", cell)
            if countryside and not town:      # in a town, its own gate or castle is no news
                near = _nearest(data, x, y)
        if not cell and settlement:
            cell = settlement
    else:
        room = (data.get("interiors") or {}).get(cell.lower())
        if not room and cyr.get("cell"):
            num = str(cyr["cell"]).lower()
            room = next((r for r in (data.get("interiors") or {}).values() if r["c"] == num), None)
        if room:
            cell, town, zone = room["n"], room["t"], room["z"]
        else:
            town = _town_of("", cell)
        # "Imperial City Waterfront, The Bloated Float": a district of the city like the others
        cell = re.sub(r"^Imperial City Waterfront\b", "Imperial City, Waterfront", cell)
        settlement = cell
    zone = _TOWN_ZONE.get(town) or zone
    region = AREAS[zone]["region"] if zone in AREAS else ""
    if town and town != settlement.split(",")[0].strip().lower():
        settlement = f"{landmass_title(town)}, {settlement}" if settlement else landmass_title(town)
    return {
        "landmass": "cyrodiil", "world": "cyrodiil", "profile": profile_for(zone), "cell": cell, "settlement": settlement,
        "region_id": region.lower(), "region": region, "zone": zone, "cell_id": "" if outside else str(cyr.get("cell") or "").lower(), "side": AREAS[zone]["side"] if zone in AREAS else "",
        "is_exterior": outside, "weather": loc.get("weather") or "", "near": near, "source": "Cyrodiil for OpenMW",
    }


def landmass_title(town):
    return " ".join(w[:1].upper() + w[1:] for w in town.split(" "))


# ── who the people are ──────────────────────────────────────────────────────

def take_home(target):
    """The mod marks where its people are from with hidden factions (CYP_home_Bruma). Turn that into
    target['home'] / target['home_zone'] and drop it from the faction list: it is no organisation."""
    if not isinstance(target, dict):
        return target
    factions = target.get("factions")
    if not isinstance(factions, list):
        return target
    keep, home = [], None
    for f in factions:
        m = re.match(r"cyp_home_(\w+)$", str(f.get("id") if isinstance(f, dict) else f).strip().lower())
        if m:
            home = home or HOMES.get(m.group(1))
        else:
            keep.append(f)
    if len(keep) == len(factions):
        return target
    out = dict(target, factions=keep)
    names = []
    for f in keep:
        name = (f.get("name") or f.get("id") or "") if isinstance(f, dict) else str(f)
        rank = f.get("rank_name") if isinstance(f, dict) else None
        if name:
            names.append(f"{name} ({rank})" if rank else name)
    out["faction"] = ", ".join(names) or "None"
    if home:
        out["home"], out["home_zone"] = home
    return out


# ── the Emperor, his council and his death ──────────────────────────────────
# Cyrodiil's council.lua seats these people (seat.lua) and would pull them back to their chairs.
# They have no script of Morrowind's kind, so nothing else tells that they can't come along.

EMPEROR = "cyp_emperoruriel"
COUNCIL_ROOM = "014684"
_THRONE_GUARDS = {"cyp_guard_imperialcity_cha_mw", "cyp_guard_imperialcity_cha_fw"}    # they serve elsewhere too

# The mod's global CYP_emperor_dead, sent by the game among the journal stages: how far the news has come.
# 0 he lives; 1 at once; 2 after 1 day; 3 after 3; 4 after 5; 5 after 14.
EMPEROR_DEAD = "cyp_emperor_dead"
_SINCE = {1: "less than a day ago", 2: "a day or two ago", 3: "a few days ago", 4: "one or two weeks ago", 5: "some weeks ago"}


def _id(target):
    return str((target or {}).get("id") or "").strip().lower() if isinstance(target, dict) else ""


def _councilor(rid):
    return rid == "cyp_ocato" or rid.startswith("cyp_council_")


def _in_council_room(location):
    """location: what the game sent (loc['cyr']) or what resolve() made of it (cell_id)."""
    if not isinstance(location, dict):
        return False
    cyr = location.get("cyr") if isinstance(location.get("cyr"), dict) else {}
    return str(cyr.get("cell") or location.get("cell_id") or "").lower() == COUNCIL_ROOM


def mark_post(target, location):
    """target['at_post'] for the guards beside the throne: their kind walks the city as well."""
    if _id(target) in _THRONE_GUARDS and _in_council_room(location):
        return dict(target, at_post=True)
    return target


def stays_put(target):
    """Why this person never leaves with the player or meets them elsewhere, or None."""
    rid = _id(target)
    if rid == EMPEROR:
        return "you are the Emperor, your place is in the White-Gold Tower, and you go nowhere with petitioners"
    if _councilor(rid):
        return "you sit on the Elder Council and your place is in the council chamber of the White-Gold Tower"
    if rid in _THRONE_GUARDS and target.get("at_post"):
        return "you stand guard beside the throne and may not leave your post"
    return None


def hears_from(target, location):
    """From which stage of EMPEROR_DEAD on this person knows, as in the mod's own dialogue (its tools/talk.py):
    the council 1, the Imperial City and the captains 2, the other cities 4, the countryside 5. Also: whoever
    travels with the player or is in the council chamber 1, visitors like the place they are in, other lands 5."""
    target = target if isinstance(target, dict) else {}
    location = location if isinstance(location, dict) else {}
    rid = _id(target)
    if _councilor(rid) or _in_council_room(location) or target.get("follower_state") in ("follow", "wait"):
        return 1
    if rid.startswith("cyp_captain_"):
        return 2
    towns = [str(target.get("home") or "").lower()]
    if location.get("world") == "cyrodiil":
        towns.append(str(location.get("settlement") or "").split(",")[0].strip().lower())
    if any(t.startswith("imperial city") for t in towns):
        return 2
    return 4 if any(t in _TOWN_ZONE and not t.startswith("the ") for t in towns) else 5


def news_lines(stage, close=False, narrator=False):
    """Prompt lines for someone who knows that the Emperor is dead. close: of the council or there with the player."""
    if not stage:
        return []
    line = (f"GREAT NEWS OF THESE DAYS: Emperor Uriel Septim VII is dead, killed in the council chamber of the White-Gold Tower "
            f"{_SINCE.get(stage, _SINCE[5])}. If anything else here sounds as if he were alive, it is out of date. Nobody has "
            "been named to follow him; High Chancellor Ocato and the Elder Council govern.")
    if narrator:
        pass
    elif close:
        line += " The reports of that day contradict each other, and the player is named in some of them."
    else:
        line += " Every account of the killing is different, and you do not know who did it."
    return [line]


def tells_his_death(event):
    """Is this entry for the player's deeds the Emperor's death? Everybody reads those deeds at once, so it stays out."""
    return bool(re.search(r"\buriel septim\b.*\b(was killed by|died|drowned)\b", str(event or ""), re.IGNORECASE))


_HIM = re.compile(r"\b(emperor|uriel|majesty)\b", re.IGNORECASE)
_DEAD = re.compile(r"\b(dead|died|death|dies|kill\w*|slain|slay\w*|slew|murder\w*|assassin\w*|regicide|late emperor|empty throne|"
                   r"throne (is|stands|was) empty)\b", re.IGNORECASE)


def _tells(text):
    return bool(_HIM.search(text) and _DEAD.search(text))


def without_his_death(value):
    """Shared chronicles (a text, a list or a log) without what gives his death away, for those who haven't heard."""
    if isinstance(value, str):
        if not _tells(value):
            return value
        return " ".join(s for s in re.split(r"(?<=[.!?])\s+", value) if not _tells(s))
    if isinstance(value, list):
        return [v for v in value if not _tells(str(v))]
    if isinstance(value, dict):
        return {k: without_his_death(v) for k, v in value.items()}
    return value


def home_places(target, location):
    """Names of the places someone with a home knows as their own (for the lore library)."""
    zone = target.get("home_zone")
    names = [target["home"]]
    if zone in AREAS:
        names += [AREAS[zone]["region"], AREAS[zone]["side"]]
    cell = str((location or {}).get("cell") or "") if isinstance(location, dict) else ""
    if target["home"].lower() in cell.lower():
        names.insert(0, cell)
    return names


def home_lines(target, info):
    """Prompt lines for someone met away from home, or [] (their home is where they are)."""
    home = (target or {}).get("home") if isinstance(target, dict) else None
    if not home:
        return []
    here = f"{(info or {}).get('settlement') or ''} {(info or {}).get('cell') or ''}".lower()
    if home.lower() in here:
        return []
    zone = target.get("home_zone")
    if home.endswith("countryside") and (info or {}).get("world") == "cyrodiil" and (info or {}).get("side") == AREAS[zone]["side"]:
        return []
    area = AREAS[zone]
    return ["### Where You Are From",
            f"- You are from {home} in Cyrodiil, in {area['region']}. You are not at home here: you know your own country well, "
            "and this place only as a visitor does.", ""]


# ── meeting places ──────────────────────────────────────────────────────────

def _spec(spots):
    return [",".join(str(v) for v in s) for s in spots]


def _place(label, spots):
    return {"kind": "spot", "label": label, "cells": _spec(spots)}


def find_place(text, town, tokens):
    """A meeting place in Cyrodiil: dict(kind='spot', label, cells=['cell,x,y,z,yaw', ...]) or None.
    The first spot is where to wait; any others are out-of-the-way spots to walk up from."""
    data = installed()
    if not data:
        return None
    q = clean_name(re.sub(r"\s+", " ", str(text or "").strip().strip(".!?\"'"))).lower()
    q = re.sub(r"^(the|at the|at)\s+", "", q)
    town = _town_of("", str(town or "")) or str(town or "").strip().lower()
    towns, rooms = data.get("towns") or {}, data.get("interiors") or {}

    def of_town(key):
        return _place(towns[key]["n"], towns[key]["spots"])

    def of_room(key):
        r = rooms[key]
        if r["t"] and r["in"]:
            return _place(r["n"], [r["in"]])
        if r["out"]:
            return _place(r["n"].split(",")[0], [r["out"]])
        return _place(r["n"], [r["in"]]) if r["in"] else None

    if q in towns:
        return of_town(q)
    for key in (q, f"{town}, {q}", f"{town} {q}"):
        if key in towns:
            return of_town(key)
        if key in rooms:
            return of_room(key)
    want = tokens(q)
    if not want:
        return None
    best = None
    cands = [(k, "town") for k in towns] + [(k, "room") for k in rooms] + \
            [(p, "place") for p in data.get("places") or [] if p[3]]
    for item, kind in cands:
        name = item if kind != "place" else item[0]
        have = set(tokens(name))
        if not all(t in have or (len(t) >= 5 and any(h.startswith(t) for h in have)) for t in want):
            continue
        if kind == "room" and not (rooms[item]["in"] or rooms[item]["out"]):
            continue
        local = kind == "room" and rooms[item]["t"] == town and bool(town)
        # Back rooms ("... Basement") only when asked for by name: fewest extra words wins.
        score = (0 if local else 1, len(have) - len(want), {"town": 0, "place": 1, "room": 2}[kind], len(name), name)
        if best is None or score < best[0]:
            best = (score, item, kind)
    if not best:
        return None
    _, item, kind = best
    if kind == "town":
        return of_town(item)
    return of_room(item) if kind == "room" else _place(item[0], [item[3]])


def is_city(text):
    """'Bruma' -> True. Used to prefer the real city over an unfinished namesake in another mod."""
    return clean_name(str(text or "")).strip().lower() in (installed().get("towns") or {})


def rooms_in(town):
    """Names of the interiors in a town, without the town's name."""
    town = _town_of("", str(town or ""))
    out = []
    for r in (installed().get("interiors") or {}).values():
        if town and r["t"] == town:
            out.append(r["n"].split(",", 1)[1].strip() if "," in r["n"] else r["n"])
    return sorted(set(out))
