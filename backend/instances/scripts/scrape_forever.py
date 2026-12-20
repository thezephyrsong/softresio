"""Rebuild backend/instances/forever/*.json from Wowhead's Forever loot guides (item lists) and boss pages (drop chances).
Usage: python scrape_forever.py [barrow hyjal ony] [--discover | --snippet [--all] | --import FILE | --refresh | --fix-slots | --strip-tooltips]   (needs: requests)
Wowhead blocks scripts on boss pages, so their drop tables come from your browser:
  1. --discover (once)   finds each boss page using the loot guides; writes bosses.json and browser_export.js
  2. paste browser_export.js into the browser console on wowhead.com; it saves wowhead_drops.json
  3. --import wowhead_drops.json, then run normally (repeat 2-3 to pick up new drops)
Item data is cached in ./cache; --refresh re-downloads it.
"""
import json, pathlib, re, sys, time
import xml.etree.ElementTree as ET
import requests

CACHE = pathlib.Path(__file__).resolve().parent / "cache"
OUT = pathlib.Path(__file__).resolve().parents[1] / "forever"
GUIDE = "https://www.wowhead.com/forever/guide/raids/{}/rewards-loot-item-levels"
OVERVIEW = "https://www.wowhead.com/forever/guide/raids/{}"
NPC_PAGE = "https://www.wowhead.com/forever/npc={}"
OBJECT_PAGE = "https://www.wowhead.com/forever/object={}"
ZONE_PAGE = "https://www.wowhead.com/forever/zone={}"
ITEM_XML = "https://www.wowhead.com/forever/item={}&xml"
# Loot the guides leave out (secret bosses, chests, separate encounters): guide slug -> [(name, "npc"|"object", id)]
EXTRA_SOURCES = {
    "barrow-deeps": [
        ("Sonya Darkhollow", "object", 651023),   # Cache of the Warden
        ("Darlissa and Ravus", "npc", 259906),  # a two-boss fight: same name = one boss, two NPCs
        ("Darlissa and Ravus", "npc", 259905),  # Ravus drops the tier pieces
        ("Del'lynar Songwood", "object", 665113), # Del'lynar's Effects
        ("Umbrinoth", "npc", 259913),             # secret boss
	("Trash", "zone", 16871),
	("Trash", "npc", 260151),  # Hoarfrost Revenant
        ("Trash", "npc", 260152),  # Frost Elemental
        ("Trash", "npc", 260154),  # Frost Giant
        ("Trash", "npc", 260433),  # Fungal Abomination
        ("Trash", "npc", 260451),  # Forlorn Sentinel
        ("Trash", "npc", 260452),  # Phantom Druid
        ("Trash", "npc", 260455),  # Doomed Naturalist
        ("Trash", "npc", 260456),  # Spectral Wildkin
        ("Trash", "npc", 260575),  # Deathvenom Spider
        ("Trash", "npc", 265694),  # Deathvenom Crawler
        ("Trash", "npc", 265713),  # Fungal Brute
        ("Trash", "npc", 266586),  # Deepfrost Weaver
        ("Trash", "npc", 266590),  # Deepscar Yeti
        ("Trash", "npc", 266592),  # Deepscar Wendigo
        ("Trash", "npc", 266595),  # Deepscar Seer
        ("Trash", "npc", 266598),  # Deepscar Brute
        ("Trash", "npc", 266605),  # Deepfrost Matriarch
        ("Trash", "npc", 266749),  # Ice Elemental
        ("Trash", "npc", 267527),  # Blackmaw Totemic
        ("Trash", "npc", 267528),  # Blackmaw Avenger
        ("Trash", "npc", 267530),  # Blackmaw Augur
        ("Trash", "npc", 267531),  # Blackmaw Defender
        ("Trash", "npc", 267532),  # Blackmaw Shaman
        ("Trash", "npc", 267533),  # Blackmaw Warrior
        ("Trash", "npc", 267535),  # Blackmaw Ursa
        ("Trash", "npc", 267799),  # Blackmaw Hunter
        ("Trash", "npc", 267834),  # Crystal Revenant
        ("Trash", "npc", 267967),  # Vor'danaar Huntress
        ("Trash", "npc", 267968),  # Vor'danaar Sentinel
        ("Trash", "npc", 267969),  # Vor'danaar Priestess
        ("Trash", "npc", 268017),  # Vor'danaar Wildkin
        ("Trash", "npc", 268252),  # Nightsaber
        ("Trash", "npc", 269090),  # Hungering Felhound
        ("Trash", "npc", 271356),  # Stone Giant
        ("Trash", "npc", 271381),  # Rime Elemental
        ("Trash", "npc", 271405),  # Legashi Spiritcaller
        ("Trash", "npc", 271411),  # Legashi Warlock
        ("Trash", "npc", 271412),  # Legashi Slayer
        ("Trash", "npc", 271418),  # Fel Imp
        ("Trash", "npc", 271494),  # Vor'danaar Jailer
    ],
    "hyjal-summit": [
        ("Trash", "zone", 16597),
	("Trash", "npc", 253745),  # Steelbark Ancient
        ("Trash", "npc", 256477),  # Druid of the Talon
        ("Trash", "npc", 256478),  # Druid of the Claw
        ("Trash", "npc", 256502),  # Frostsaber
        ("Trash", "npc", 256506),  # Blackthorne Ranger
        ("Trash", "npc", 260786),  # Stone Giant
        ("Trash", "npc", 260787),  # Elder Frostsaber
        ("Trash", "npc", 262443),  # Underdusk Frenzy
        ("Trash", "npc", 263298),  # Dryad
        ("Trash", "npc", 263338),  # Rotting Keeper
        ("Trash", "npc", 265016),  # Seeping Wretch
        ("Trash", "npc", 265265),  # Howling Matriarch
        ("Trash", "npc", 265272),  # Blackthorne Ranger
    ],
}
# Bosses whose pages can't be worked out automatically: guide slug -> {guide section name: [(kind, id, page name)]}
MANUAL_SOURCES = {
    "hyjal-summit": {
        "Time-Lost Battalion": [("npc", 250081, "Vaelorian")],
        "Council of Thorns": [("npc", 250085, "Mave Whisperwind")],
        "Gharalis the Abyssal": [("npc", 250075, "Gharalis the Abyssal")],
        "Nythus the Dreambound": [("object", 673725, "Dreambound Cache")],
        "The Wild King": [("npc", 256466, "The Wild King")],
    },
    "onyxias-lair-overview": {"Onyxia": [("npc", 10184, "Onyxia")]},
}
# Boss order in the loot browser: guide slug -> names, first to last (anything not listed goes at the end)
BOSS_ORDER = {
    "barrow-deeps": ["Chillhowl", "Khalith the Dreadspinner", "Amethrax", "Elder Tangleclaw", "Well of Sorrow",
                     "Darlissa and Ravus", "Del'lynar Songwood", "Sonya Darkhollow", "Umbrinoth"],
    "hyjal-summit": ["Bandalar", "Old Gloomlurker", "Gharalis the Abyssal", "Kathris the Haunted",
                     "Ancient of Decay", "Time-Lost Battalion", "Sylvestris Dusksong",
                     "Anara Chillwind", "Elder Minderel", "Tracker Stillwind",
                     "Council of Thorns", "Nythus the Dreambound", "The Wild King"],
}
# Drops that Wowhead's boss tables don't list (yet): raid file -> {boss name: [item ids]}.
# They are added to every build whatever their quality or drop chance (so the 90% blue shards stay in).
# Sources: guides and loot lists; move an item if Wowhead later shows it dropping from another boss.
MANUAL_DROPS = {
    "barrow": {
        "Chillhowl": [277172],                  # Corrupted Chillhowl Shard
        "Khalith the Dreadspinner": [277174],   # Corrupted Dreadspinner Shard
        "Elder Tangleclaw": [277175],           # Corrupted Tangleclaw Shard
        "Well of Sorrow": [277178],             # Corrupted Sorrowful Shard
        "Amethrax": [277179],                   # Corrupted Amethrax Shard
        "Sonya Darkhollow": [
            276786,  # Quel'Shalla, the Perfect Darkness (quest reward from her Darkened Glaive)
            278944,  # Waistguard of the Inexorable
            278978,  # Bracers of Unending Watch
            279503,  # Talons of the Iron Raven
        ],
        "Umbrinoth": [
            278608, 278613, 278655, 278678, 278913, 278917, 278922, 278923, 278924, 278925,
            278946, 278956, 278985, 278990, 280573,
        ],
    },
}
# Guide sections to leave out, e.g. one that an extra source above replaces: guide slug -> [section names]
DROP_SECTIONS = {}

# file: (instance id, name, shortname, guide slug)
RAIDS = {
    "barrow": (201, "Barrow Deeps", "bd", "barrow-deeps"),
    "hyjal": (202, "Hyjal Summit", "hs", "hyjal-summit"),
    "ony": (203, "Onyxia's Lair", "ony", "onyxias-lair-overview"),
}
CLASSES = ["Warrior", "Paladin", "Hunter", "Rogue", "Priest", "Shaman", "Mage", "Warlock", "Druid"]

# Tier tokens have no slot in the item data, but the name says which slot they are for
TOKEN_SLOTS = {"Helm": "Head", "Pauldrons": "Shoulder", "Chestguard": "Chest", "Gloves": "Hands",
               "Boots": "Feet", "Leggings": "Legs", "Belt": "Waist", "Bracers": "Wrist"}

def token_slot(name):
    m = re.match(r"Corrupted (\w+) of the ", name)
    return TOKEN_SLOTS.get(m.group(1)) if m else None

def get(url, patient=True):
    """Fetch politely; wait and retry if Wowhead starts refusing requests."""
    for wait in ((30, 120, 300, None) if patient else (None,)):
        time.sleep(1.5)
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 softresio"}, timeout=30)
        if r.status_code not in (403, 429) or wait is None:
            break
        print(f"got {r.status_code}, waiting {wait}s...", file=sys.stderr)
        time.sleep(wait)
    r.raise_for_status()
    return r

def item_xml(item_id):
    """Item XML, cached on disk so a rerun only fetches what is missing."""
    path = CACHE / f"{item_id}.xml"
    if path.exists():
        return path.read_bytes()
    data = get(ITEM_XML.format(item_id)).content
    if b"<item " in data:
        CACHE.mkdir(exist_ok=True)
        path.write_bytes(data)
    return data

def parse_guide(page):
    """Return [(boss, [item ids])] from the guide markup, using the headings under 'Loot by Boss'."""
    page = page.replace("\\/", "/").replace('\\"', '"')
    start = re.search(r"\[h2[^\]]*\][^\[]*Loot by Boss", page)
    if not start:
        one = re.search(r"\[h[23][^\]]*\]\s*(\w+) Loot Table\s*\[/h[23]\]", page)
        if not one:
            return []
        chunk = re.split(r"\[h[23]", page[one.end():])[0]
        return [(one.group(1), [int(i) for i in dict.fromkeys(re.findall(r"\[item=(\d+)", chunk))])]
    body = page[start.end():].split("[h2")[0]
    parts = re.split(r"\[h3[^\]]*\](.*?)\[/h3\]", body)
    return [(boss.strip(), [int(i) for i in dict.fromkeys(re.findall(r"\[item=(\d+)", chunk))])
            for boss, chunk in zip(parts[1::2], parts[2::2])]

def item(item_id):
    x = ET.fromstring(item_xml(item_id)).find("item")
    if x is None:
        raise RuntimeError(f"item {item_id} not found")
    tip = x.findtext("htmlTooltip", "")
    chance = re.search(r"Drop Chance: ([\d.]+)%", tip)
    # drop Wowhead-only lines that the in-game tooltip doesn't show
    tip = re.sub(r'<div class="whtt-(?:sellprice|extra)[^"]*">.*?</div>', "", tip, flags=re.S)
    slot = x.findtext("inventorySlot", "") or token_slot(x.findtext("name", "")) or ""
    kind = x.findtext("subclass", "")
    limit = re.search(r"Classes:(.*?)(?:<br|</div|</td)", tip, re.S)
    classes = [c for c in CLASSES if limit and c in limit.group(1)] or CLASSES
    return {"id": item_id, "name": x.findtext("name"), "quality": int(x.find("quality").get("id")),
            "icon": x.findtext("icon") + ".jpg", "tooltip": tip if STORE_TOOLTIPS else "",
            "slots": [slot] if slot else [], "types": [kind] if kind else [],
            "classes": classes, "dropsFrom": [],
            "chance": float(chance.group(1)) if chance else 0}

def listing_rows(page):
    """The item table of a Wowhead NPC or object page: the 'drops' (NPC) or 'contains' (object) listview."""
    for name in ("drops", "contains"):
        m = re.search(r"id: '%s'.*?data:\s*(?=\[)" % name, page, re.S)
        if m:
            return json.JSONDecoder().raw_decode(page, m.end())[0]
    raise RuntimeError("no drop table found")

def source_drops(kind, source_id):
    """Observed drops of one NPC, object, or zone: {item id: row}, cached on disk."""
    path = CACHE / f"{kind}_{source_id}.json"
    if path.exists():
        rows = json.loads(path.read_text())
    else:
        url_map = {"npc": NPC_PAGE, "object": OBJECT_PAGE, "zone": ZONE_PAGE}
        try:
            page = get(url_map[kind].format(source_id), patient=False).text
        except requests.HTTPError as e:
            raise RuntimeError(f"{e}; Wowhead blocks scripts on these pages, use the browser export (see browser_export.js)")
        rows = listing_rows(page)
        CACHE.mkdir(exist_ok=True)
        path.write_text(json.dumps(rows))

    # On a zone page, the 'drops' listview includes BOTH boss drops and zone/trash drops.
    # Only keep rows where sourcemore has the zone ID ("z") and no NPC/boss fields ("t", "bd").
    if kind == "zone":
    	rows = [
        	r for r in rows
        	if not any(s.get("bd") for s in r.get("sourcemore", []))
    	]
    return {r["id"]: r for r in rows if "id" in r}

def npc_drops(npc_id):
    return source_drops("npc", npc_id)

SOURCE_KINDS = {1: "npc", 2: "object"}

def sources(item_id):
    """Where Wowhead says an item drops: [{"kind", "id", "name", "zone", "boss"}] (NPCs and objects such as chests)."""
    x = ET.fromstring(item_xml(item_id)).find("item")
    try:
        more = json.loads("{" + x.findtext("json", "") + "}").get("sourcemore", [])
    except ValueError:
        return []
    return [{"kind": SOURCE_KINDS[m["t"]], "id": m["ti"], "name": m.get("n", ""), "zone": m.get("z"), "boss": bool(m.get("bd"))}
            for m in more if m.get("t") in SOURCE_KINDS and "ti" in m]

# The site shows Wowhead's live tooltip on hover, so the tooltip HTML no longer needs to be stored.
# Set to True to store it again (only needed if USE_WOWHEAD_TOOLTIPS is false in frontend/src/item.tsx).
STORE_TOOLTIPS = False
# Wowhead marks items only one faction can get with a "side" on the boss table rows (1 Alliance, 2 Horde)
FACTION_SIDES = {1: "alliance", 2: "horde"}
MIN_QUALITY = 3      # 2 = green, 3 = blue, 4 = epic
BLUE_MAX_CHANCE = 75 # blues that drop more often than this (shards, currencies) are left out; epics are always kept

def is_gear(row):
    """Epics and tier tokens always; blues too, unless they drop almost every time."""
    if token_slot(row.get("name", "")):
        return True
    quality = row.get("quality", 0)
    if quality >= 4:
        return True
    if quality >= MIN_QUALITY:
        return not (row.get("outof") and 100 * row.get("count", 0) / row["outof"] > BLUE_MAX_CHANCE)
    return False

def find_npcs(sections, reserved=(), skip=()):
    """Which boss/chest pages belong to each guide section: {section index: {(kind, id): name}}."""
    seen = [[src for i in ids for src in sources(i)] for _, ids in sections]
    found, claimed, zones = {}, set(reserved), {}
    for n, (boss, _) in enumerate(sections):  # exact name matches first
        if boss in skip:
            continue
        for src in seen[n]:
            if src["name"].lower() == boss.lower():
                found.setdefault(n, {})[(src["kind"], src["id"])] = src["name"]
                claimed.add((src["kind"], src["id"]))
                zones[src["zone"]] = zones.get(src["zone"], 0) + 1
    raid_zone = max(zones, key=zones.get) if zones else None
    for n, (boss, _) in enumerate(sections):
        if n in found or boss in skip or boss.lower().startswith("trash"):
            continue
        for src in seen[n]:  # e.g. councils and chests: other sources in the raid that no other boss has claimed
            key = (src["kind"], src["id"])
            if key not in claimed and (src["zone"] == raid_zone if raid_zone else src["boss"]):
                found.setdefault(n, {})[key] = src["name"]
        if n not in found:
            print(f"{boss}: sources seen on its items: "
                  f"{sorted({(s_['kind'], s_['id'], s_['name'], s_['zone']) for s_ in seen[n]})[:6]}", file=sys.stderr)
    return found

BOSSES_FILE = pathlib.Path(__file__).resolve().parent / "bosses.json"

def chance(row):
    """Drop chance in percent from a boss/chest row; 0 (shown as <1%) when Wowhead has no kill counts for it."""
    return round(100 * row["count"] / row["outof"], 2) if row.get("outof") and row.get("count") else 0

def build_from_bosses(iid, name, short, bosses_cfg, manual=None):
    """Build an instance straight from its boss/chest pages: bosses_cfg = [{"name", "sources": [{"kind", "id", "name"}]}]."""
    items, bosses, npcs = {}, [], []
    for b in bosses_cfg:
        boss_id = len(bosses) + 1
        found = 0
        for src in b["sources"]:
            try:
                rows = source_drops(src["kind"], src["id"])
            except Exception as e:
                print(f"{b['name']}: could not read {src['kind']} {src['id']} ({e})", file=sys.stderr)
                continue
            npcs.append({"id": src["id"], "name": src.get("name", b["name"]), "bossId": boss_id})
            for i, row in rows.items():
                if is_gear(row):
                    if i not in items:
                        items[i] = item(i)
                    side = FACTION_SIDES.get(row.get("side"))
                    if side and items[i].get("faction") != side:
                        items[i]["faction"] = side
                        print(f"  faction: {items[i]['name']} is {side}-only")
                    items[i].pop("chance", None)
                    items[i]["dropsFrom"].append({"npcId": src["id"], "bossId": boss_id,
                                                  "chance": chance(row)})
                    found += 1
            if rows and not found:
                first = next(iter(rows.values()))
                print(f"{b['name']}: {len(rows)} rows but none counted as gear, first row: {first}", file=sys.stderr)
        for item_id in (manual or {}).get(b["name"], []):  # hand-listed drops of this boss
            if not any(n["bossId"] == boss_id for n in npcs):  # its page gave nothing: use the first source as the NPC
                npcs.append({"id": b["sources"][0]["id"], "name": b["sources"][0].get("name", b["name"]), "bossId": boss_id})
            npc_id = next(n["id"] for n in npcs if n["bossId"] == boss_id)
            if item_id not in items:
                items[item_id] = item(item_id)
            if not any(d["bossId"] == boss_id for d in items[item_id]["dropsFrom"]):
                items[item_id]["dropsFrom"].append({"npcId": npc_id, "bossId": boss_id,
                                                    "chance": items[item_id].get("chance", 0)})
                found += 1
            items[item_id].pop("chance", None)
        if found:
            bosses.append({"id": boss_id, "name": b["name"]})
        else:
            npcs = [n for n in npcs if n["bossId"] != boss_id]
            print(f"{b['name']}: no drops found, left out", file=sys.stderr)
    return {"id": iid, "name": name, "shortname": short, "raid": True,
            "bosses": bosses, "npcs": npcs, "items": list(items.values())}

def discover(slug):
    """Find the boss/chest pages of a raid from the loot guide and the items' source data (no boss pages needed)."""
    page = get((OVERVIEW if slug.endswith("-overview") else GUIDE).format(slug)).text
    sections = [(b, ids) for b, ids in parse_guide(page) if ids and b not in DROP_SECTIONS.get(slug, [])]
    for _, ids in sections:
        for i in ids:
            item_xml(i)  # makes sure the item's source data is saved
    manual = MANUAL_SOURCES.get(slug, {})
    reserved = {(k, i) for _, k, i in EXTRA_SOURCES.get(slug, [])} | {(k, i) for v in manual.values() for k, i, _ in v}
    found = find_npcs(sections, reserved, skip=set(manual))
    cfg = []
    for n, (boss, _) in enumerate(sections):
        if boss.lower().startswith("trash"):
            continue
        if boss in manual:
            cfg.append({"name": boss, "sources": [{"kind": k, "id": i, "name": nm} for k, i, nm in manual[boss]]})
        elif n in found:
            cfg.append({"name": boss, "sources": [{"kind": k, "id": i, "name": nm or boss} for (k, i), nm in found[n].items()]})
        else:
            print(f"{boss}: boss page not found, add it to MANUAL_SOURCES in the script", file=sys.stderr)
    for boss, kind, source_id in EXTRA_SOURCES.get(slug, []):
        existing = next((b for b in cfg if b["name"] == boss), None)  # same name = another NPC of the same boss
        entry = {"kind": kind, "id": source_id, "name": boss}
        if existing:
            existing["sources"].append(entry)
        else:
            cfg.append({"name": boss, "sources": [entry]})
    order = BOSS_ORDER.get(slug, [])
    return sorted(cfg, key=lambda b: order.index(b["name"]) if b["name"] in order else len(order))

SNIPPET = r"""// Paste into the browser console on any wowhead.com page. Saves wowhead_drops.json when it finishes.
// If Wowhead starts refusing requests it waits and retries; if it keeps refusing it stops and downloads what it has.
// Progress is kept in this browser, so you can run it again later and it carries on where it stopped.
(async () => {
  const ids = %s;
  const KEY = 'softresio_export';
  const out = JSON.parse(localStorage.getItem(KEY) || '{}');
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(out)); } catch (e) { console.warn('could not save progress', e); } };
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const download = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(out)], {type: 'application/json'}));
    a.download = 'wowhead_drops.json';
    a.click();
  };
  const table = t => {  // the drop table of a page, or null if the page has none
    const m = t.match(/id: '(?:drops|contains)'[\s\S]*?data:\s*(?=\[)/);
    if (!m) return null;
    let i = m.index + m[0].length, j = i, depth = 0, str = false, esc = false;
    for (; j < t.length; j++) {
      const c = t[j];
      if (str) { if (esc) esc = false; else if (c === '\\') esc = true; else if (c === '"') str = false; }
      else if (c === '"') str = true;
      else if (c === '[') depth++;
      else if (c === ']' && --depth === 0) { j++; break; }
    }
    return JSON.parse(t.slice(i, j));
  };
  let todo = ids.filter(([k, i]) => !(k + ':' + i in out)), done = 0, stopped = false;
  console.log(todo.length + ' pages to fetch (' + (ids.length - todo.length) + ' already saved)');
  for (const [kind, id] of todo) {
    const key = kind + ':' + id;
    let rows = null;
    for (let attempt = 0; attempt < 4 && rows === null; attempt++) {
      let res, t = '';
      try { res = await fetch(`/forever/${kind}=${id}`); t = await res.text(); } catch (e) { res = null; }
      const normal = res && res.ok && t.length > 30000;  // a real Wowhead page; refusals and challenges are tiny
      if (normal) { rows = table(t) || []; break; }  // a real page without a drop table means it drops nothing
      const wait = 30 * (attempt + 1);
      console.warn(`${key}: Wowhead refused (status ${res ? res.status : 'none'}), waiting ${wait}s (try ${attempt + 1}/4)`);
      await sleep(wait * 1000);
    }
    if (rows === null) { console.error('Still refused at ' + key + '. Stopping; run this again in a while to carry on.'); stopped = true; break; }
    out[key] = rows; save(); done++;
    console.log(`ok ${key} (${rows.length} rows) [${done}/${todo.length}]`);
    await sleep(2500 + Math.random() * 1500);
  }
  download();
  if (!stopped) { localStorage.removeItem(KEY); console.log('Done. wowhead_drops.json downloaded.'); }
  else console.log('Partial wowhead_drops.json downloaded. Import it, then paste the script again later to fetch the rest.');
})();
"""

def write_snippet(config, all_pages=False):
    """browser_export.js: by default only the pages that aren't saved in ./cache yet."""
    ids = sorted({(src["kind"], src["id"]) for raid in config.values() for b in raid for src in b["sources"]})
    if not all_pages:
        ids = [i for i in ids if not (CACHE / f"{i[0]}_{i[1]}.json").exists()]
    (BOSSES_FILE.parent / "browser_export.js").write_text(SNIPPET % json.dumps([list(i) for i in ids]))
    return len(ids)

if __name__ == "__main__":
    failed = False
    if "--refresh" in sys.argv:  # forget the saved item data (not the boss tables)
        for f in CACHE.glob("*.xml"):
            f.unlink()
    if "--snippet" in sys.argv:  # rewrite browser_export.js: only the pages not saved yet (--all for every page)
        n = write_snippet(json.loads(BOSSES_FILE.read_text()), all_pages="--all" in sys.argv)
        print(f"browser_export.js now fetches {n} pages")
        sys.exit(0)
    if "--import" in sys.argv:  # load wowhead_drops.json, saved from the browser with browser_export.js
        src = pathlib.Path(sys.argv[sys.argv.index("--import") + 1])
        CACHE.mkdir(exist_ok=True)
        data = json.loads(src.read_text())
        for key, rows in data.items():
            (CACHE / (key.replace(":", "_") + ".json")).write_text(json.dumps(rows))
        print(f"imported {len(data)} boss/chest drop tables")
        sys.exit(0)
    if "--strip-tooltips" in sys.argv:  # empty the stored tooltip HTML in the existing files, no downloads
        for f in sorted(OUT.glob("*.json")):
            data = json.loads(f.read_text())
            before = f.stat().st_size
            for it in data["items"]:
                it["tooltip"] = ""
            f.write_text(json.dumps(data, indent=2) + "\n")
            print(f"{f.stem}: {before // 1024} KB -> {f.stat().st_size // 1024} KB")
        sys.exit(0)
    if "--fix-slots" in sys.argv:  # patch the existing files, no downloads
        for f in sorted(OUT.glob("*.json")):
            data = json.loads(f.read_text())
            n = 0
            for it in data["items"]:
                slot = token_slot(it["name"])
                if slot and not it["slots"]:
                    it["slots"] = [slot]
                    n += 1
            f.write_text(json.dumps(data, indent=2) + "\n")
            print(f"{f.stem}: filled {n} slots")
        sys.exit(0)
    wanted = [a for a in sys.argv[1:] if a in RAIDS] or list(RAIDS)
    config = json.loads(BOSSES_FILE.read_text()) if BOSSES_FILE.exists() else {}
    discovering = "--discover" in sys.argv  # one time: find the boss pages, using the loot guides
    for file, raid in ((f, RAIDS[f]) for f in wanted):
        try:
            if discovering:
                config[file] = discover(raid[3])
                BOSSES_FILE.write_text(json.dumps(config, indent=2) + "\n")
                print(f"{file}: found {len(config[file])} bosses")
                continue
            elif file in config:
                data = build_from_bosses(*raid[:3], config[file], MANUAL_DROPS.get(file))
            else:
                raise RuntimeError("boss list not set up yet: run once with --discover")
        except Exception as e:  # keep the existing file if a raid fails
            print(f"{file}: FAILED: {e}", file=sys.stderr)
            failed = True
            continue
        path = OUT / f"{file}.json"
        before = {}
        if path.exists():
            old = json.loads(path.read_text())
            names = {b["id"]: b["name"] for b in old["bosses"]}
            before = {(it["id"], names.get(d["bossId"], "?")): it["name"] for it in old["items"] for d in it["dropsFrom"]}
        names = {b["id"]: b["name"] for b in data["bosses"]}
        after = {(it["id"], names[d["bossId"]]): it["name"] for it in data["items"] for d in it["dropsFrom"]}
        if before:  # compared by boss name, so reordering bosses doesn't show up as changes
            for key in sorted(after.keys() - before.keys(), key=lambda k: (k[1], after[k])):
                print(f"  new: {after[key]} ({key[1]})")
            for key in sorted(before.keys() - after.keys(), key=lambda k: (k[1], before[k])):
                print(f"  gone: {before[key]} ({key[1]})")
        path.write_text(json.dumps(data, indent=2) + "\n")
        print(f"{file}: {len(data['bosses'])} bosses, {len(data['items'])} items")
    if discovering:
        print(f"saved bosses.json and browser_export.js ({write_snippet(config)} pages). Next: paste browser_export.js "
              "into the console on wowhead.com, then run: python scrape_forever.py --import <path to wowhead_drops.json>")
    sys.exit(failed)