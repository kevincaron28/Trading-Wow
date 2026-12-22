"""Free AI writes new show lines ahead of time; nothing a model writes airs unchecked (Kevin, Dec 22 2026: "maybe ai
generated script for free?").

Why ahead of time and not during the nightly run: the show's plan is made once on a GitHub runner and every render part,
on GitHub and on Kevin's PC, uses it. A model in that step would be one more thing that can fail at 3 AM, and GitHub's free
model service (GitHub Models) closed on July 30, 2026. So a model only proposes lines for the banks in show_lines.py and
show_script.py; show_lines.vet() refuses any line with a figure, a price, buy or sell, a cause, a prediction, a Blizzard
character name, a famous quote or an unknown proper name; a person (or Claude in a pull request) picks from what is left;
and test_show_lines.py checks every bank line again on every change. Story lines and their figures never come from a model.

  python3 studio3d/script_ai.py propose --slot aside-alchemy --provider ollama   # model on this computer (free, offline)
  python3 studio3d/script_ai.py propose --slot tag-zip --provider gemini          # Google's free tier, GEMINI_API_KEY set
  python3 studio3d/script_ai.py vet --file lines.txt [--slot ...]                  # lines pasted from any AI chat, one a line

Providers (none is set up today; each needs Kevin's yes, see media/ROADMAP.md item 39):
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
    a = ap.parse_args(argv)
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
