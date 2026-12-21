"""Look check for the price cards (Dec 21 2026): plans a real episode's cards and saves each one as a PNG, plus one sheet
with all of them, with no 3D and no voice. Run by .github/workflows/goldcandle-card-preview.yml, which pushes the
pictures to branch card-previews, so a card change can be looked at before it reaches a show.

  python media/card_preview.py --episode media-plan/episode.json --out card-previews
"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from PIL import Image
import broadcast_v2 as v2


def main():
    a = argparse.ArgumentParser(); a.add_argument("--episode", type=pathlib.Path, required=True); a.add_argument("--out", type=pathlib.Path, required=True)
    args = a.parse_args(); ep = json.loads(args.episode.read_text()); args.out.mkdir(parents=True, exist_ok=True)
    cards = []
    for i, s in enumerate(ep["scenes"]):
        card, geo = v2.card_static(ep, s)
        im = v2.draw_card_dynamic(card, geo, s, 6.0, False)
        bg = Image.new("RGBA", im.size, v2.INK + (255,)); bg.alpha_composite(im); bg = bg.convert("RGB")
        name = f"{ep['kind']}-{i + 1}-{s['label'].lower().replace(' ', '-')}.png"; bg.save(args.out / name); cards.append(bg)
        print(name, "icon" if s.get("icon") else "no icon", "|", s.get("about") or "")
    if cards:
        w, h = cards[0].size; cols = 2; rows = (len(cards) + 1) // 2
        sheet = Image.new("RGB", (cols * w + 30, rows * h + (rows + 1) * 15), v2.INK)
        for i, c in enumerate(cards): sheet.paste(c, (15 + (i % cols) * w, 15 + (i // cols) * (h + 15)))
        sheet.save(args.out / f"{ep['kind']}-sheet.png")


if __name__ == "__main__":
    main()
