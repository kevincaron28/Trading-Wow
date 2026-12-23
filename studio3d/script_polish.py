"""A free AI pass that tightens a show's wording before it is voiced; every figure stays the real data's (Kevin, Dec 23:
"should we use AI to generate script or ideas to make this polished and professional? (free ai)", then "Start both").

What it does: once per show, at plan time (show3d.plan, before any line is voiced), the show's lines go to a small open
model with what each line must keep word for word (its figures, item names, places and names). The model may only reword.
Every reply line then passes a hard gate (gate() below); a line that fails keeps its original wording. Any error, a
timeout, no model or a reply that can't be read gives the original script: this pass can never fail or stop a show.

The gate, per line (original -> reply):
  - every figure (a number or number word with its unit: "3 gold, 51 silver", "84 percent", "seven day") is in the reply,
    unchanged and in the same order, and the reply has no other figure;
  - every name (item, place, faction, goblin, show) is in the reply as often as in the original, and the reply adds none
    (a capitalised word that starts a sentence must be an everyday word or already in the original);
  - up stays up and down stays down (show_emotes.DOWN_WORDS and UP below); a story or hook keeps its fact words (sold,
    listed, average, index, cheaper, hours ...) as often as before, and the fact or direction word right beside each
    figure stays beside it ("30 sold, 23 listed" can't become "30 listed, 23 sold");
  - nothing show_lines.vet() refuses that the original didn't already have (buy or sell, a cause, a prediction, money,
    later-expansion places, Blizzard characters, a famous quote); a bank line that passed vet() must still pass it;
  - no longer than the original + 10% (words, the show's timing unit: show_script.seconds), and the whole show no longer
    than before; then show_script.check() on the whole show (numbers from the data, names from the scenes).
Not sent at all: the sign-off (its subscribe line is fixed), Grix's verdict (the only line that advises, from his verdict
table in show_verdicts.py) and Blizzard news stories (Blizzard's own words, and a news Short that lists changes must say
each one as written, show_script.check).

Free model, no account and no key: GitHub's free model service closed on July 30, 2026 (GitHub changelog
2026-07-30-github-models-is-now-retired), so the show workflow runs llama.cpp's llama-server on its own runner with a small
Apache-2.0 model (Qwen2.5-1.5B-Instruct, Q4_K_M, about 1.1 GB). This pass starts the server, asks once and stops it
before any voice model loads (ROADMAP P18: a second big model next to the voices killed a runner).

Switches (environment):
  GOLDCANDLE_AI_POLISH          on | off (default off; the show workflow reads repository variable GOLDCANDLE_AI_POLISH)
  GOLDCANDLE_AI_POLISH_SERVER   command that starts an OpenAI-compatible server (the workflow sets it), else none is started
  GOLDCANDLE_AI_POLISH_URL      chat completions address (default http://127.0.0.1:8091/v1/chat/completions; Ollama on
                                a PC works too: http://127.0.0.1:11434/v1/chat/completions with GOLDCANDLE_AI_POLISH_MODEL)
  GOLDCANDLE_AI_POLISH_MODEL    model name sent in the request (llama-server ignores it)
  GOLDCANDLE_AI_POLISH_TIMEOUT  seconds for the whole pass, server start included (default 90)
Log: polish.json in the plan folder (before/after and why per line) and POLISH lines in the job log.

  python3 studio3d/script_polish.py try --episodes eps [--kinds daily] [--out polish.json]   # try the pass on episodes
  python3 studio3d/script_polish.py summary polish.json                                     # what it changed, as markdown
"""
from __future__ import annotations
import json, os, pathlib, re, shlex, subprocess, sys, time, urllib.request
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import show_lines as L  # noqa: E402
import show_script as S  # noqa: E402
from show_emotes import DOWN_WORDS  # noqa: E402

URL = "http://127.0.0.1:8091/v1/chat/completions"
TIMEOUT = 90.0
GROWTH = 1.10          # a reply line may be at most 10% longer than the original (in words)
SKIP_ROLES = ("sign", "verdict")  # the closer carries the subscribe line; Grix's call comes only from his verdict table
FACT_ROLES = ("story", "hook", "verdict")   # (verdicts are never sent; kept here in case that changes)
PERSONA = {"grix": "Grix, the lead anchor: a smooth goblin showman, warm and money-wise",
           "zip": "Zip, at the alert wall: young, quick and excited, short punchy words",
           "mags": "Mags, the raid desk: a calm, steady goblin raid leader (he/him)",
           "fenwick": "Fenwick, the ledger: an ancient goblin with dry wit"}

UNITS = {"gold", "silver", "copper", "percent", "hundred", "thousand", "million", "billion"}
NUMWORDS = set(L.NUMBER_WORDS) | {"one", "zero"}
UP = re.compile(r"\b(up|rose|rises?|rising|jump(ed|s)?|climb(ed|s)?|higher|pricier|gain(ed|s|er)?|soar(ed|s)?|leap(t|s)?)\b", re.I)
FACT_WORDS = set("""sold sell sells selling sellers buyers bought listed listing listings average index gainer faller record high
low highest lowest cheaper cheapest pricier less more profit profits materials cost costs day days hour hours week weeks
sales above below under after before cut side""".split())
ADVICE = ("buy now", "sell now", "you should", "invest", "guaranteed")
# Everyday words a reply may start a sentence with (anything else capitalised must be in the original: no new names).
STARTERS = set("""the a an and but so now then here there this that these those it its it's they their we we're our you you're
your what who how why when where well yes no oh look today tonight up down over on in at for from with after before still
just not big small about another more less some every all both first last next new fresh quick strong steady easy watch see
keep check eyes stay mind count nice good great what's that's here's there's let's straight right sure plenty biggest top
prices price market markets raiders raid traders players buyers bargain bargains""".split())
NOT_NAMES = {"I", "I'm", "I'll", "I've", "I'd"}
TOKEN = re.compile(r"\d[\d,.]*\d|\d|[A-Za-z][\w'’&-]*")
ALLOWED_CHARS = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,!?'’:;-")


def enabled():
    return os.environ.get("GOLDCANDLE_AI_POLISH", "off").strip().lower() in ("1", "on", "true", "yes")


# --------------------------------------------------------------------------------------------------------- the locks
def _tokens(text):
    """[(token, sentence_start)] for words and numbers, with the separators that matter for figures kept as tokens."""
    out, start = [], True
    for m in re.finditer(r"\d[\d,.]*\d|\d|[A-Za-z][\w'’&-]*|[.!?:]|,", str(text)):
        t = m.group(0)
        if t in ".!?:": start = True; out.append((t, False)); continue
        if t == ",": out.append((t, False)); continue
        out.append((t, start)); start = False
    return out


def _numeric(t):
    return t[0].isdigit() or t.lower() in NUMWORDS


def figures(text):
    """The figures a line says, in order: runs of numbers, number words and their units. A comma joins only a price's
    parts ("3 gold, 51 silver"); anything else after a comma is a new figure ("15 silver, 43 percent" is two)."""
    toks = [t for t, _ in _tokens(text)] + ["."]; out, cur, has = [], [], False
    for k, t in enumerate(toks):
        if t != "," and (_numeric(t) or t.lower() in UNITS):
            cur.append(t.lower() if not t[0].isdigit() else t); has = has or _numeric(t); continue
        if t == "," and cur and cur[-1] in ("gold", "silver") and k + 2 < len(toks) and toks[k + 1][0].isdigit() \
                and toks[k + 2].lower() in ("silver", "copper"):
            cur[-1] += ","; continue
        if cur and has: out.append(" ".join(cur))
        cur, has = [], False
    return out


def anchors(text):
    """Each figure with the fact or direction word right beside it, in order: ("about", "30", "sold") style triples, so a
    reply can't swap which figure was sold and which was listed, or which one fell."""
    toks = [t for t, _ in _tokens(text)]; out = []; k = 0
    side = lambda w: _stem(w) if (_stem(w) in {_stem(x) for x in FACT_WORDS} or DOWN_WORDS.fullmatch(w) or UP.fullmatch(w)) else ""
    while k < len(toks):
        if _numeric(toks[k]):
            j = k
            while j + 1 < len(toks) and (_numeric(toks[j + 1]) or toks[j + 1].lower() in UNITS or toks[j + 1] == ","): j += 1
            while toks[j] == ",": j -= 1
            out.append((side(toks[k - 1]) if k else "", side(toks[j + 1]) if j + 1 < len(toks) else ""))
            k = j + 1; continue
        k += 1
    return out


def names(text, known=frozenset(), strict=False):
    """Names a line says (a Counter): runs of capitalised words, "of"/"the" allowed inside ("Flask of Supreme Power").
    An everyday word that starts a sentence ("The", "On") is not part of a name. A run that starts a sentence counts when
    it has two or more capitalised words or its word is a known name; with strict (story, hook and verdict lines) any
    capitalised word that starts a sentence and isn't an everyday word counts ("Herbs moved most")."""
    toks = _tokens(text); out = Counter(); i = 0
    cap = lambda w: w[:1].isalpha() and w[0].isupper() and w not in NOT_NAMES
    while i < len(toks):
        t, start = toks[i]
        if cap(t):
            if start and t.lower() in STARTERS and t not in known:   # "The GoldCandle ..." -> "GoldCandle ..."
                if i + 1 < len(toks) and cap(toks[i + 1][0]): toks[i + 1] = (toks[i + 1][0], False)
                i += 1; continue
            run, j, caps = [t], i + 1, 1
            while j < len(toks):
                w = toks[j][0]
                if cap(w): run.append(w); caps += 1; j += 1; continue
                if w in ("of", "the") and j + 1 < len(toks) and cap(toks[j + 1][0]): run.append(w); j += 1; continue
                break
            if caps == 1 and t.lower() in NUMWORDS: pass   # "Seven day average": a figure, counted by figures()
            elif not start or caps > 1 or t in known or strict:
                out[" ".join(run)] += 1
            i = j; continue
        i += 1
    return out


def known_names(episodes):
    have = set(L.VOCAB)
    for ep in (episodes or {}).values():
        for s in ep.get("scenes", []):
            for f in ("title", "label", "about", "strap_title"):
                have.update(w for w in TOKEN.findall(str(s.get(f) or "")) if w[:1].isupper())
    return frozenset(have)


def _stem(w):
    w = w.lower(); return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def fact_words(text):
    """The words a story's facts hang on (sold, listed, average, index ...), counted; "gainers" counts as "gainer"."""
    stems = {_stem(w) for w in FACT_WORDS}
    return Counter(_stem(w) for w in TOKEN.findall(str(text)) if _stem(w) in stems)


def locks(text, known=frozenset(), role=None):
    """What a reply must keep, for the prompt: figures in order, then names."""
    return figures(text) + sorted(names(text, known, role in FACT_ROLES))


def _words(t):
    return len(str(t).split())


FILLER = set("""that this these those there their they them then than with from into onto over just very what when where
which while your yours here have been were will would could should about also only even much such some well that's it's
there's here's what's""".split())


def content_words(t):
    """The words that carry meaning (four letters or more, not a filler word), lower case, without a plural s."""
    out = set()
    for w in TOKEN.findall(str(t)):
        l = w.lower().strip("'’")
        if len(l) < 4 or l in FILLER or l[0].isdigit(): continue
        out.add(l[:-1] if l.endswith("s") and not l.endswith("ss") else l)
    return out


def _subsequence(short, long):
    it = iter(long)
    return all(w in it for w in short)


def gate(orig, new, role="story", known=frozenset()):
    """Reasons a reply line can't replace the original ([] = it may)."""
    o, n = str(orig).strip(), str(new or "").strip(); why = []
    if not n: return ["empty"]
    if "\n" in n or "{" in n or "}" in n: why.append("not one plain line")
    odd = sorted({c for c in n if c not in ALLOWED_CHARS and c not in o})
    if odd: why.append(f"odd characters {''.join(odd)!r}")
    if not re.search(r"[.!?]$", n): why.append("no end punctuation")
    if _words(n) > _words(o) * GROWTH: why.append(f"longer: {_words(n)} words, was {_words(o)}")
    fo, fn = figures(o), figures(n)
    if fo != fn: why.append(f"figures changed: {fn} for {fo}")
    strict = role in FACT_ROLES
    no, nn = names(o, known, strict), names(n, known, strict)
    if no != nn: why.append(f"names changed: {dict(nn)} for {dict(no)}")
    olow = {w.lower() for w in TOKEN.findall(o)}
    for t, start in _tokens(n):
        if start and t[0].isalpha() and t[0].isupper() and t not in NOT_NAMES and t.lower() not in STARTERS \
                and t.lower() not in olow and t not in known:
            why.append(f"new word {t!r} starts a sentence")
    for rx, what in ((DOWN_WORDS, "down"), (UP, "up")):
        if bool(rx.search(o)) != bool(rx.search(n)): why.append(f"{what} words changed")
    if role in FACT_ROLES and fact_words(o) != fact_words(n):
        why.append(f"fact words changed: {dict(fact_words(n))} for {dict(fact_words(o))}")
    if role in FACT_ROLES and fo == fn and anchors(o) != anchors(n):
        why.append(f"words beside the figures changed: {anchors(n)} for {anchors(o)}")
    # Dec 23 preview with the real model: two kept lines only cut words ("Flasks, elixirs and potions" -> "Flasks", "Zip,
    # show me" -> "Zip, show") and one dropped the word that said what moved ("Raid consumable prices" -> "consumables").
    # A fact line keeps every content word it had; a talk line may not be a plain cut of the original.
    if role in FACT_ROLES:
        lost = sorted(content_words(o) - content_words(n))
        if lost: why.append(f"drops words: {', '.join(lost)}")
    ow, nw = [w.lower() for w in TOKEN.findall(o)], [w.lower() for w in TOKEN.findall(n)]
    if role not in FACT_ROLES and len(nw) < len(ow) and _subsequence(nw, ow): why.append("only cuts words from the line")
    for p in L._BAN:   # nothing the bank gate refuses that the original didn't say already
        m = p.search(n)
        if m and not p.search(o): why.append(f"adds {m.group(0)!r}")
    for a in ADVICE:
        if a in n.lower() and a not in o.lower(): why.append(f"adds {a!r}")
    if role not in FACT_ROLES and not L.vet(o) and L.vet(n): why.append("bank gate: " + "; ".join(L.vet(n)))
    return why


# --------------------------------------------------------------------------------------------------------- the model
def sendable(b):
    if b.get("role") in SKIP_ROLES: return False
    if b.get("kind") == "news" and b.get("role") == "story": return False
    return bool(str(b.get("voice") or "").strip())


def messages(beats, known=frozenset()):
    lines = [dict(id=i, who=S.NAMES.get(b["speaker"], b["speaker"]), role=b.get("role"), text=b["voice"],
                  keep=locks(b["voice"], known, b.get("role"))) for i, b in enumerate(beats) if sendable(b)]
    who = sorted({b["speaker"] for b in beats if sendable(b)})
    system = ("You edit the spoken script of GoldCandle, a World of Warcraft: Forever auction house news Short hosted by "
              "original goblins. WoW: Forever is set before The Burning Crusade. Speakers: " +
              "; ".join(PERSONA[w] for w in who if w in PERSONA) + ".\n"
              "Reword each line so it sounds natural and tight when said aloud, in its speaker's own voice.\n"
              "Hard rules: keep every text in \"keep\" exactly as written (numbers, units, item names, places), figures in "
              "the same order; add no number, price, percent, name or place; up stays up and down stays down; never say "
              "buy, sell, invest, because, will, soon or what happens next; never make a line longer; one sentence stays "
              "about one sentence. If a line is already good, return it unchanged.\n"
              "Reply with JSON only: {\"lines\": [{\"id\": <id>, \"text\": \"<line>\"}]}")
    return [dict(role="system", content=system), dict(role="user", content=json.dumps(dict(lines=lines), ensure_ascii=False))]


def parse(reply):
    """{id: text} from the model's reply (a JSON object with "lines", or a bare list), {} when it can't be read."""
    s = str(reply or "")
    s = re.sub(r"^```(?:json)?|```$", "", s.strip()).strip()
    for a, z in (("{", "}"), ("[", "]")):
        i, j = s.find(a), s.rfind(z)
        if i < 0 or j <= i: continue
        try:
            data = json.loads(s[i:j + 1])
        except ValueError:
            continue
        rows = data.get("lines") if isinstance(data, dict) else data
        if not isinstance(rows, list): continue
        out = {}
        for r in rows:
            if isinstance(r, dict) and isinstance(r.get("text"), str):
                try: out[int(r.get("id"))] = r["text"].strip().strip('"“”').strip()
                except (TypeError, ValueError): pass
        return out
    return {}


def _post(url, body, timeout):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=max(1.0, timeout)) as r:
        out = json.loads(r.read().decode())
    return out["choices"][0]["message"]["content"]


def ask_model(msgs, timeout=None):
    """One chat call to the local OpenAI-compatible server; starts it first (and always stops it) when
    GOLDCANDLE_AI_POLISH_SERVER is set, so its memory is free again before the voices load."""
    timeout = float(timeout or os.environ.get("GOLDCANDLE_AI_POLISH_TIMEOUT") or TIMEOUT)
    end = time.monotonic() + timeout
    url = os.environ.get("GOLDCANDLE_AI_POLISH_URL") or URL
    cmd = os.environ.get("GOLDCANDLE_AI_POLISH_SERVER", "").strip()
    proc = None
    try:
        if cmd:
            proc = subprocess.Popen(shlex.split(cmd), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            health = url.split("/v1/")[0] + "/health"
            while True:
                if proc.poll() is not None: raise RuntimeError(f"model server stopped (exit {proc.returncode})")
                try:
                    with urllib.request.urlopen(health, timeout=2) as r:
                        if r.status == 200: break
                except Exception:
                    pass
                if time.monotonic() > end: raise TimeoutError("model server did not start in time")
                time.sleep(0.5)
        body = dict(model=os.environ.get("GOLDCANDLE_AI_POLISH_MODEL", "local"), messages=msgs, temperature=0.4,
                    max_tokens=1200, response_format=dict(type="json_object"))
        return _post(url, body, end - time.monotonic())
    finally:
        if proc and proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=10)
            except subprocess.TimeoutExpired: proc.kill(); proc.wait()


# --------------------------------------------------------------------------------------------------------- the pass
def polish(show, episodes, out=None, ask=None, force=False):
    """{(speaker, original line): new line} for the lines the model improved and the gate kept; {} when the pass is off or
    anything goes wrong. Writes out/polish.json (before/after and reasons) when out is a folder."""
    log = dict(on=bool(force or enabled()), lines=[], kept=0, refused=0, error=None, seconds=0.0)
    if not log["on"]:
        return {}
    t0 = time.monotonic(); beats = show["beats"]; known = known_names(episodes); mapping = {}
    try:
        reply = (ask or ask_model)(messages(beats, known))
        got = parse(reply)
        if not got: raise ValueError("the reply had no lines that could be read")
        changed = {}
        for i, b in enumerate(beats):
            if not sendable(b) or i not in got: continue
            new = got[i]
            if new == b["voice"]: continue
            why = gate(b["voice"], new, b.get("role"), known)
            log["lines"].append(dict(id=i, speaker=b["speaker"], role=b.get("role"), before=b["voice"], after=new,
                                     kept=not why, why=why))
            if not why: changed[i] = new
        # whole show: never longer than before; drop the lines that grew most until it fits
        def total(ch): return sum(S.seconds(ch.get(i, b["voice"])) for i, b in enumerate(beats))
        base = total({})
        for i in sorted(changed, key=lambda i: _words(beats[i]["voice"]) - _words(changed[i])):
            if total(changed) <= base + 1e-9: break
            changed.pop(i); _refuse(log, i, "the show would run longer")
        # whole show: show_script.check (numbers from the data, names from the scenes); a line that breaks it goes back
        def ok(ch):
            try:
                S.check(dict(show, beats=[dict(b, voice=ch.get(i, b["voice"])) for i, b in enumerate(beats)]), episodes)
                return True
            except ValueError:
                return False
        if not ok(changed):
            for i in list(changed):
                if not ok({i: changed[i]}): changed.pop(i); _refuse(log, i, "show_script.check refused it")
            if not ok(changed): [_refuse(log, i, "show_script.check refused the set") for i in changed]; changed = {}
        mapping = {(beats[i]["speaker"], beats[i]["voice"]): v for i, v in changed.items()}
    except Exception as e:   # any error, timeout or unreadable reply: the original script
        log["error"] = f"{type(e).__name__}: {e}"[:300]; mapping = {}
    log["kept"] = sum(1 for l in log["lines"] if l["kept"]); log["refused"] = sum(1 for l in log["lines"] if not l["kept"])
    log["seconds"] = round(time.monotonic() - t0, 1)
    _report(log, out)
    return mapping


def _refuse(log, i, why):
    for l in log["lines"]:
        if l["id"] == i and l["kept"]: l["kept"] = False; l["why"] = [why]


def _report(log, out):
    if log["error"]:
        print(f"POLISH off for this show, original script kept: {log['error']}", flush=True)
    else:
        print(f"POLISH {log['kept']} lines reworded; {log['refused']} rewordings refused by the gate (those lines stay as written); "
              f"{log['seconds']}s", flush=True)
    for l in log["lines"]:
        print(f"POLISH {'kept ' if l['kept'] else 'refused'} {l['speaker']:8s} {l['role']:7s} {l['before']!r} -> {l['after']!r}"
              + ("" if l["kept"] else f"  ({'; '.join(l['why'])})"), flush=True)
    if out:
        p = pathlib.Path(out); p = p / "polish.json" if p.is_dir() or not p.suffix else p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding="utf-8")


def apply(beats, mapping):
    """Put the kept lines into a show's beats (in place; the original goes in "polished_from"); returns how many changed."""
    n = 0
    for b in beats:
        v = mapping.get((b["speaker"], b["voice"]))
        if v: b["polished_from"] = b["voice"]; b["voice"] = v; n += 1
    return n


def summary(log):
    """Markdown lines for the job summary: what the pass changed and why a rewording was refused."""
    head = f"**AI polish:** {log['kept']} lines reworded, {log['refused']} refused, {log['seconds']} s"
    out = [head + (f" (off for this show: {log['error']})" if log.get("error") else "")]
    for l in log["lines"]:
        out.append(f"- {'kept' if l['kept'] else 'refused'} ({l['speaker']}, {l['role']}): {l['before']} -> {l['after']}"
                   + ("" if l["kept"] else f" ({'; '.join(l['why'])})"))
    return "\n".join(out)


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("try", help="run the pass on episodes (needs a model server, see the switches above)")
    t.add_argument("--episodes", required=True); t.add_argument("--kinds", nargs="*"); t.add_argument("--out")
    t.add_argument("--mode", choices=S.LENGTHS)
    m = sub.add_parser("summary", help="print a polish.json as markdown"); m.add_argument("file")
    a = ap.parse_args(argv)
    if a.cmd == "summary":
        print(summary(json.loads(pathlib.Path(a.file).read_text(encoding="utf-8")))); return None
    eps = {}
    files = sorted(pathlib.Path(a.episodes).glob("*/episode.json")) or sorted(pathlib.Path(a.episodes).glob("*.json"))
    for f in files:
        e = json.loads(f.read_text()); k = e.get("kind", f.parent.name)
        if not a.kinds or k in a.kinds: eps[k] = e
    show = S.build(eps, mode=a.mode); S.check(show, eps)
    mapping = polish(show, eps, out=a.out, force=True)
    apply(show["beats"], mapping); S.check(show, eps)
    for b in show["beats"]: print(f"{b['speaker']:8} {b['role']:7} {b['voice']}")
    return mapping


if __name__ == "__main__":
    main()
