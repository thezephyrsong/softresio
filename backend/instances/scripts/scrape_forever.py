"""Rebuild backend/instances/forever/*.json from Wowhead's Forever loot guides.
Usage: python scrape_forever.py [barrow hyjal ony] [--refresh]   (needs: requests)
Items are cached in ./cache; --refresh downloads them again."""
import json, pathlib, re, sys, time
import xml.etree.ElementTree as ET
import requests

CACHE = pathlib.Path(__file__).resolve().parent / "cache"
OUT = pathlib.Path(__file__).resolve().parents[1] / "forever"
GUIDE = "https://www.wowhead.com/forever/guide/raids/{}/rewards-loot-item-levels"
OVERVIEW = "https://www.wowhead.com/forever/guide/raids/{}"
ITEM_XML = "https://www.wowhead.com/forever/item={}&xml"
# file: (instance id, name, shortname, guide slug)
RAIDS = {
    "barrow": (201, "Barrow Deeps", "bd", "barrow-deeps"),
    "hyjal": (202, "Hyjal Summit", "hs", "hyjal-summit"),
    "ony": (203, "Onyxia's Lair", "ony", "onyxias-lair-overview"),
}
CLASSES = ["Warrior", "Paladin", "Hunter", "Rogue", "Priest", "Shaman", "Mage", "Warlock", "Druid"]

def get(url):
    """Fetch politely; wait and retry if Wowhead starts refusing requests."""
    for wait in (30, 120, 300, None):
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
    slot = x.findtext("inventorySlot", "")
    kind = x.findtext("subclass", "")
    limit = re.search(r"Classes:(.*?)(?:<br|</div|</td)", tip, re.S)
    classes = [c for c in CLASSES if limit and c in limit.group(1)] or CLASSES
    return {"id": item_id, "name": x.findtext("name"), "quality": int(x.find("quality").get("id")),
            "icon": x.findtext("icon") + ".jpg", "tooltip": tip,
            "slots": [slot] if slot else [], "types": [kind] if kind else [],
            "classes": classes, "dropsFrom": [],
            "chance": float(chance.group(1)) if chance else 0}

def helm_tokens():
    """Onyxia's tier tokens aren't in the guide table, so look for them near the one known ID."""
    found = []
    for item_id in range(279028, 279037):
        try:
            if item(item_id)["name"].startswith("Corrupted Helm of"):
                found.append(item_id)
        except Exception:
            pass
    if len(found) != 3:
        print(f"warning: found {len(found)} of 3 helm tokens", file=sys.stderr)
    return found

def build(iid, name, short, slug):
    sections = [(b, ids) for b, ids in parse_guide(get((OVERVIEW if slug.endswith("-overview") else GUIDE).format(slug)).text) if ids]
    if not sections:
        raise RuntimeError(f"no loot found for {name}; check the URL and page markup")
    if slug.startswith("onyxias"):
        sections = [(sections[0][0], sections[0][1] + helm_tokens())]
    items, chances, bosses, npcs = {}, {}, [], []
    for n, (boss, ids) in enumerate(sections, 1):
        bosses.append({"id": n, "name": boss})
        npcs.append({"id": n, "name": boss, "bossId": n})
        for i in ids:
            if i not in items:
                items[i] = item(i)
                chances[i] = items[i].pop("chance")
            items[i]["dropsFrom"].append({"npcId": n, "bossId": n, "chance": chances[i]})
    return {"id": iid, "name": name, "shortname": short, "raid": True,
            "bosses": bosses, "npcs": npcs, "items": list(items.values())}

if __name__ == "__main__":
    failed = False
    if "--refresh" in sys.argv:
        for f in CACHE.glob("*.xml"):
            f.unlink()
    wanted = [a for a in sys.argv[1:] if a in RAIDS] or list(RAIDS)
    for file, raid in ((f, RAIDS[f]) for f in wanted):
        try:
            data = build(*raid)
        except Exception as e:  # keep the existing file if a raid fails
            print(f"{file}: FAILED: {e}", file=sys.stderr)
            failed = True
            continue
        (OUT / f"{file}.json").write_text(json.dumps(data, indent=2) + "\n")
        print(f"{file}: {len(data['bosses'])} bosses, {len(data['items'])} items")
    sys.exit(failed)
