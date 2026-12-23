"""Free AI writes new show lines ahead of time; nothing a model writes airs unchecked (Kevin, Dec 22 2026: "maybe ai
generated script for free?").

Why ahead of time and not during the nightly run: the show's plan is made once on a GitHub runner and every render part,
on GitHub and on Kevin's PC, uses it. A model in that step would be one more thing that can fail at 3 AM, and GitHub's free
model service (GitHub Models) closed on July 30, 2026. So a model only proposes lines for the banks in show_lines.py and
show_script.py; show_lines.vet() refuses any line with a figure, a price, buy or sell, a cause, a prediction, a Blizzard
character name, a famous quote or an unknown proper name; a person (or Claude in a pull request) picks from what is left;
and test_show_lines.py checks every bank line again on every change. Story lines and their figures never come from a model.
(Since Dec 23 a separate, switchable pass, studio3d/script_polish.py, may reword a show's lines at plan time; its gate keeps
every figure, name and up/down word exactly, and it runs a small open model on the GitHub runner itself.)

  python3 studio3d/script_ai.py propose --slot aside-alchemy --provider ollama   # model on this computer (free, offline)
  python3 studio3d/script_ai.py propose --slot tag-zip --provider gemini          # Google's free tier, GEMINI_API_KEY set
  python3 studio3d/script_ai.py vet --file lines.txt [--slot ...]                  # lines pasted from any AI chat, one a line

Growing the big bank (studio3d/line_bank.py) a part at a time, free, with nothing installed (media/NEW_LINES.md):
  python3 studio3d/script_ai.py brief --part react_b.up_big --n 30        # prints a prompt to paste into ChatGPT or Gemini
  python3 studio3d/script_ai.py vet --part react_b.up_big --file reply.txt --save   # keeps what passes, in line_parts_extra.json
  python3 studio3d/script_ai.py parts                                     # every part name and how many it holds
A kept part joins every line it pairs with, so one good reaction adds a handful of lines.

Providers (none is set up today; each needs Kevin's yes, see media/ROADMAP.md item 46):
  ollama: OLLAMA_HOST (default http://127.0.0.1:11434), GOLDCANDLE_AI_MODEL (default qwen2.5:3b, fits a 6 GB card).
  gemini: GEMINI_API_KEY, GOLDCANDLE_AI_MODEL (default gemini-2.5-flash). Free tier: Google may use the prompts to improve
          its products, which is fine here (the prompt holds only public show lines).
Output: a JSON review file (default goldcandle-lines-<slot>.json) with kept and refused lines and why. Nothing is written
into the banks by this script.
"""
from __future__ import annotations
import argparse, json, os, pathlib, re, sys, urllib.request

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import show_lines as L  # noqa: E402

PERSONA = {"grix": "Grix, the smug, warm, money-wise goblin host", "zip": "Zip, a young, fast, excited goblin at the alert wall",
           "mags": "Mags, a calm goblin raid leader (he/him)", "fenwick": "Fenwick, an ancient goblin with dry wit"}
WHAT = {"aside": "a one-line tradeskill aside said right after a story about a {trade} item, speaking to players of that trade",
        "tag": "the word back {who} says after the host thanks them on air", "goblin": "a goblin trading-floor quip",
        "reset-open": "the host's hello on the weekly reset day; it must contain the text {{with}} right after Grix's name"}


def slot_info(slot):
    banks = dict(L.all_banks())
    if slot not in banks: raise SystemExit(f"unknown slot {slot!r}; one of: {', '.join(sorted(banks))}")
    head, _, rest = slot.partition("-")
    if head == "aside": who, what = "grix", WHAT["aside"].format(trade=rest)
    elif head == "tag": who, what = rest, WHAT["tag"].format(who=rest.title())
    elif slot == "reset-open": who, what = "grix", WHAT["reset-open"]
    else: who, what = "grix", WHAT["goblin"]
    return who, what, L.texts(banks[slot]), (("with",) if slot == "reset-open" else ())


import line_bank as B  # noqa: E402

PART_WHAT = {"greet": "a short greeting sentence Grix says before his name, for a {k} market day",
             "ident": "how Grix names himself after the greeting; it must contain Grix{{with}} or Grix here{{with}}",
             "close_pre": "one to two words Grix says just before 'Subscribe for WoW Forever deals.'",
             "toss_lead": "a short lead-in sentence before Grix hands over to the {k} desk",
             "toss_ask": "how Grix hands over to the {k} desk, naming that goblin",
             "reply": "what the {k} desk says back to Grix before the story, teasing it without saying it",
             "react_a": "a one or two word sound Grix makes reacting to a {k} story",
             "react_b": "Grix's short remark after a {k} story (he then thanks the desk)",
             "aside_who": "who Grix speaks to after a {k} item story: a group of players, ending with a comma",
             "aside_do": "what Grix tells those {k} players, lower case, ending with a full stop",
             "tag_a": "{k}'s short word back after Grix thanks them", "tag_b": "{k}'s second short sentence after that"}
MOOD_WORDS = {"up_big": "big price jump", "up": "small price rise", "down_big": "big price drop", "down": "small price dip",
              "gold": "neutral (no up or down)", "gap": "faction price gap", "raid_down_big": "raid supplies much cheaper",
              "raid_down": "raid supplies a bit cheaper", "raid_up_big": "raid supplies much pricier",
              "raid_up": "raid supplies a bit pricier", "raid_gold": "raid supplies about the same", "raid": "raid prep",
              "alert": "price alert (Zip)", "news": "Blizzard news (Fenwick)", "reset": "weekly reset day"}
DESK_WHO = {"alert": "zip", "gap": "zip", "raid": "mags", "raid_down": "mags", "raid_up": "mags", "news": "fenwick"}


def part_prompt(name, n=30):
    """A prompt to paste into any AI chat for new parts of one list of the big bank."""
    table = B.parts()
    if name not in table: raise SystemExit(f"unknown part {name!r}; see `script_ai.py parts`")
    lst = table[name][0]; head, _, k = name.partition(".")
    who = DESK_WHO.get(k, "grix") if head == "reply" else (k if head.startswith("tag") else "grix")
    what = PART_WHAT[head].format(k=MOOD_WORDS.get(k, (k or "").replace("_", " ")))
    return (f"You write short spoken parts of lines for GoldCandle, a World of Warcraft: Forever auction house news show hosted "
            f"by original goblins. WoW: Forever is set before The Burning Crusade, level 60: goblin towns Booty Bay, Gadgetzan, "
            f"Ratchet and Everlook of the Steamwheedle Cartel.\nSpeaker: {PERSONA[who]}.\nWrite {n} new ones: {what}.\n"
            f"Rules: at most {B.MAX.get(table[name][2], 9)} words; plain spoken English; goblin humour welcome.\n"
            "Never include a number or number word, a price, a percent, the words buy or sell, a reason why a price moved, a "
            "prediction, real money, a Blizzard character's name, a famous game quote, or anything from a later expansion "
            "(Outland, Northrend, Kezan and so on).\nOnes already used (do not repeat them):\n" +
            "\n".join("- " + t for t in lst if t) + "\nReturn only the new ones, one per line, no numbering.")


def review_parts(name, candidates):
    kept, refused = [], []
    for t in candidates:
        why = B.part_fits(name, t)
        if not why and t in kept: why = ["repeated in this reply"]
        (refused.append([t, why]) if why else kept.append(t))
    return dict(part=name, kept=kept, refused=refused)


def save_parts(name, kept):
    import json
    data = json.loads(B.EXTRA_FILE.read_text(encoding="utf-8")) if B.EXTRA_FILE.exists() else {}
    have = data.setdefault(name, [])
    for t in kept:
        if t not in have: have.append(t)
    B.EXTRA_FILE.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def prompt(slot, n=20):
    who, what, have, _ = slot_info(slot)
    return (f"You write short spoken lines for GoldCandle, a World of Warcraft auction house news show hosted by original goblins.\n"
            f"Speaker: {PERSONA[who]}.\nWrite {n} new lines: {what}.\n"
            f"Rules: at most {L.MAX_WORDS} words; end with . ! or ?; easy to say aloud; WoW goblin humour is welcome.\n"
            "Never include a number or number word, a price, a percent, the words buy or sell, a reason why a price moved, a "
            "prediction, real money, a Blizzard character's name or a famous game quote. No names except Grix, Zip, Mags, Fenwick, "
            "GoldCandle, Horde, Alliance, Blackwater.\n"
            "Lines already used (do not repeat them):\n" + "\n".join("- " + t for t in have) +
            "\nReturn only the new lines, one per line, no numbering.")


def _post(url, body, headers):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())


def ask(provider, text):
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
        model = os.environ.get("GOLDCANDLE_AI_MODEL", "qwen2.5:3b")
        return _post(f"{host}/api/generate", dict(model=model, prompt=text, stream=False, options=dict(temperature=0.9)), {})["response"]
    if provider == "gemini":
        key = os.environ.get("GEMINI_API_KEY") or sys.exit("GEMINI_API_KEY is not set")
        model = os.environ.get("GOLDCANDLE_AI_MODEL", "gemini-2.5-flash")
        out = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    dict(contents=[dict(parts=[dict(text=text)])]), {"x-goog-api-key": key})
        return "".join(p.get("text", "") for c in out.get("candidates", []) for p in c.get("content", {}).get("parts", []))
    raise SystemExit(f"unknown provider {provider!r} (ollama or gemini)")


def lines_of(reply):
    """One candidate per line, with list marks, numbering and quotes taken off."""
    out = []
    for raw in str(reply).splitlines():
        t = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", raw).strip().strip('"“”').strip()
        if t: out.append(t)
    return out


def review(slot, candidates):
    """{'kept': [...], 'refused': [[line, reasons], ...]} after the gate and against the bank already there."""
    _, _, have, ph = slot_info(slot) if slot else (None, None, [], ())
    seen = {h.lower() for h in have}; kept, refused = [], []
    for t in candidates:
        why = L.vet(t, ph)
        if t.lower() in seen: why.append("already in the bank")
        if why: refused.append([t, why])
        else: kept.append(t); seen.add(t.lower())
    return dict(slot=slot, kept=kept, refused=refused)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("propose"); p.add_argument("--slot", required=True); p.add_argument("--provider", required=True)
    p.add_argument("--n", type=int, default=20); p.add_argument("--out")
    v = sub.add_parser("vet"); v.add_argument("--file", required=True); v.add_argument("--slot"); v.add_argument("--out")
    v.add_argument("--part"); v.add_argument("--save", action="store_true")
    b = sub.add_parser("brief"); b.add_argument("--part", required=True); b.add_argument("--n", type=int, default=30)
    sub.add_parser("parts")
    a = ap.parse_args(argv)
    if a.cmd == "parts":
        for k, v_ in B.parts().items(): print(f"{k:24} {len(v_[0])}")
        return None
    if a.cmd == "brief":
        print(part_prompt(a.part, a.n)); return None
    if a.cmd == "vet" and a.part:
        res = review_parts(a.part, lines_of(pathlib.Path(a.file).read_text(encoding="utf-8")))
        if a.save and res["kept"]: save_parts(a.part, res["kept"])
        print(f"{len(res['kept'])} kept{' and saved' if a.save and res['kept'] else ''}, {len(res['refused'])} refused")
        for t, why in res["refused"]: print("  refused:", t, "|", "; ".join(why))
        return res
    if a.cmd == "propose":
        res = review(a.slot, lines_of(ask(a.provider, prompt(a.slot, a.n))))
    else:
        res = review(a.slot, lines_of(pathlib.Path(a.file).read_text(encoding="utf-8")))
    out = pathlib.Path(a.out or f"goldcandle-lines-{a.slot or 'pasted'}.json")
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(res['kept'])} kept, {len(res['refused'])} refused -> {out}")
    for t, why in res["refused"]: print("  refused:", t, "|", "; ".join(why))
    return res


if __name__ == "__main__":
    main()
