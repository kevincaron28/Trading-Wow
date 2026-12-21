"""The item's in-game icon and one short line about it, on every item card (Kevin, Dec 21 2026: "can we add short item
description or the in game image/icon for items?").

Both come from what GoldCandle already publishes for the app, nothing new is collected:
  * the icon: items.json's icon file id, drawn from Blizzard's render server at the address the app uses
    (meta.json `iconBase`, src/data/live.ts iconUrl). If it can't be fetched, the card is drawn as before.
  * the line: the item's kind from items.json (class and subclass, as the game names them) and, for a consumable, the
    "Use:" text of its tooltip (tip/<id % 64>.json, Blizzard's item API) when its first sentence is short. Copied, never
    written by us, so it can't claim anything the game doesn't.
"""
from __future__ import annotations
import io, os, pathlib, re, urllib.request

ICON_BASE = "https://render.worldofwarcraft.com/forever-us/icons/56/"
# (item class, subclass) -> the game's own name for it, for the kinds that show up on the auction house cards.
KIND = {(0, 1): "Potion", (0, 2): "Elixir", (0, 3): "Flask", (0, 4): "Scroll", (0, 5): "Food & Drink", (0, 6): "Item enhancement",
        (0, 7): "Bandage", (7, 1): "Parts", (7, 2): "Explosives", (7, 3): "Devices", (7, 5): "Cloth", (7, 6): "Leather",
        (7, 7): "Metal & Stone", (7, 8): "Meat", (7, 9): "Herb", (7, 10): "Elemental", (7, 12): "Enchanting"}
MAX_USE = 48                # longest "Use:" sentence that fits the card's one line


def use_text(lines):
    """The first sentence of a tooltip's green "Use:" line, without its cooldown, when it is short enough; else None."""
    for line in lines or []:
        text = str(line[0]) if isinstance(line, list) and line else ""
        if text.startswith("Use: "):
            text = re.sub(r"\s*\([^)]*Cooldown\)\s*$", "", text[5:]).strip()
            first = re.split(r"(?<=[a-z0-9])\.\s", text + " ", maxsplit=1)[0].rstrip(". ").strip()
            return first if 0 < len(first) <= MAX_USE else None
    return None


def about(row, tip):
    """One short line: 'Herb • Crafting reagent', 'Potion • Restores 1,350 to 2,250 mana', or None."""
    kind = KIND.get((row[3], row[4])) if isinstance(row, list) and len(row) >= 5 else None
    lines = (tip or {}).get("en") or []
    use = use_text(lines)
    reagent = any(isinstance(l, list) and l and l[0] == "Crafting Reagent" for l in lines)
    parts = [p for p in (kind, use or ("Crafting reagent" if reagent else None)) if p]
    return " • ".join(parts) or None


def attach(ep, catalog, get_tip):
    """Adds `icon` (Blizzard's icon file id) and `about` to every scene that names one item (`item`, `ruleset_item`, or
    `icon_item` where `item` would also pull candles in). get_tip(shard) -> the tip shard; any trouble leaves that scene as it was."""
    shards = {}
    for s in (ep or {}).get("scenes", []):
        item = s.get("item") or s.get("ruleset_item") or s.get("icon_item")
        row = catalog.get(str(item)) if item else None
        if not isinstance(row, list) or len(row) < 6: continue
        if re.fullmatch(r"\d{1,9}", str(row[5] or "")): s["icon"] = str(row[5])
        try:
            at = int(item) % 64
            if at not in shards: shards[at] = get_tip(at)
            line = about(row, (shards[at].get("items") or {}).get(str(item)))
        except (OSError, ValueError, KeyError, TypeError) as e:
            print("no item line for", s.get("title"), e); line = about(row, None)
        if line: s["about"] = line
    return ep


_icons: dict = {}
def icon(file_id, size):
    """The icon as a square RGBA image of `size` pixels, or None. Cached on disk (GOLDCANDLE_ICON_CACHE)."""
    from PIL import Image
    if not re.fullmatch(r"\d{1,9}", str(file_id or "")): return None
    key = (str(file_id), size)
    if key in _icons: return _icons[key]
    cache = pathlib.Path(os.environ.get("GOLDCANDLE_ICON_CACHE", "/tmp/goldcandle-icons")); path = cache / f"{file_id}.jpg"
    img = None
    try:
        if not path.is_file():
            req = urllib.request.Request(ICON_BASE + f"{file_id}.jpg", headers={"User-Agent": "GoldCandleMedia/1.0"})
            with urllib.request.urlopen(req, timeout=20) as res: data = res.read(512 * 1024)
            Image.open(io.BytesIO(data)).verify()
            cache.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
        img = Image.open(path).convert("RGBA").resize((size, size), Image.LANCZOS)
    except (OSError, ValueError) as e:
        print("no icon", file_id, e)
    _icons[key] = img
    return img
