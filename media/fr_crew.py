"""Zip's and Fenwick's French voices (ROADMAP N7, "the whole crew"), two or three options each for Kevin to pick from.

Kevin, Jan 2, 2027: "do the show". Grix (G, dock boss) and Mags (MAGS-H) have their Québécois voices; this makes samples for
the two others the same way (media/fr_cohost.py): the words and accent of a clone of a real Quebec volunteer (Common Voice,
CC0), in the voice colour of a goblin (OpenVoice V2, MIT), read by Qwen3-TTS Base (Apache-2.0). Samples only: no show uses them.

  Zip      the quick, excited young goblin of the alert wall. Lively accents, high and light colours, reference read faster.
  Fenwick  the old, dry, precise news goblin with a monocle. Grix, Mags and the first four clones are all younger men, so
           this also looks for a Quebec volunteer who gave his age as 60 or more (and, for Zip, one under 30): `seek`.

First push: every candidate in CANDS says its goblin's line three times; the report scores them (French recogniser, pitch,
pace, pauses, naturalness estimate, likeness to Grix, Mags and each other). Then PICKS names the ones kept, and the next
push writes them as zip-A.mp3 ... and a short talk between the four goblins. Nothing posts anywhere.

Usage: fr_crew.py phase | seek OUT | clones OUT | best OUT IN | convert IN OUT zip|fenwick | refs IN OUT zip|fenwick
       read OUT zip|fenwick | report OUT | talk OUT | finish OUT
"""
from __future__ import annotations
import json, os, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import goblin_fr as G, fr_cohost as C  # noqa: E402
from voice_options_fr import word_error, seconds  # noqa: E402

# (candidate, Quebec accent, goblin colour, name). Accents E, F, H: the Dec 23 clones; O1, O2 older, Y1 younger (seek).
# Colours: zipA, zipC, fenA, fenB, fenC = the English options of Dec 22 (options/; Kevin's picks were zip A and fenwick C);
# F = the round-2 French goblin "Gouailleur de Gadgetzan".
CANDS = {
    "zip": [("ZIP-1", "F", "zipA", "Zip lui-même"), ("ZIP-2", "E", "zipC", "Apprenti bricoleur"),
            ("ZIP-3", "Y1", "zipC", "Jeune apprenti"), ("ZIP-4", "Y1", "F", "Jeune gouailleur"), ("ZIP-5", "F", "zipC", "Petit gouailleur")],
    "fenwick": [("FEN-1", "E", "fenC", "Fenwick lui-même"), ("FEN-2", "O1", "fenC", "Vieux chroniqueur"),
                ("FEN-3", "O1", "fenA", "Vieux savant"), ("FEN-4", "O2", "fenB", "Archiviste"), ("FEN-5", "O2", "fenC", "Doyen du registre")],
}
TEMPO = {"zip": 1.08, "fenwick": 0.96}   # the reference clip's own pace: the clone follows it, so no line is stretched later
SEEDS = (3, 17, 41)
RATE = {"zip": (2.6, 4.6), "fenwick": (1.7, 3.3)}   # words a second that fit each goblin; a take outside is kept last
LINES = {
    "zip": "Salut la gang, ici Zip! Quand le mur se met à clignoter, moi, je tiens plus en place. J'ai couru tellement vite "
           "que j'ai échappé ma clé anglaise! Grix, lâche ton café, viens voir ça!",
    "fenwick": "Bonsoir. Ici Fenwick. Un instant, j'ajuste mon monocle. Voilà. Une lettre de Blizzard, ça se lit lentement, "
               "de la première ligne à la dernière. Un gobelin pressé signe n'importe quoi.",
}
TALK = [
    ("grix", "Bon, la gang est au complet. Zip, pourquoi tu sautes de même?"),
    ("zip", "C'est le mur, boss! Il clignote, il sonne, je sais plus où regarder!"),
    ("fenwick", "Commence par respirer, mon jeune. Ensuite, on lit. Dans cet ordre-là."),
    ("mags", "Laisse-le faire, Fenwick. Un gobelin tranquille, ça existe pas."),
    ("fenwick", "Un instant. Mon monocle."),
    ("zip", "Ah non, pas encore le monocle!"),
    ("grix", "Bon, bon, bon. On ouvre les registres, tout le monde!"),
]
# Option -> (candidate, take seed), from the first report (run 3, Jan 2, 2027; 0 to 12% of the words misheard). Three
# clearly different heights each, beside Grix (140 Hz) and Mags (102 Hz): Zip 172, 128 and 314 Hz, Fenwick 84, 147 and 112 Hz.
PICKS = {"zip-A": ("ZIP-4", 3), "zip-B": ("ZIP-1", 3), "zip-C": ("ZIP-2", 3),
         "fenwick-A": ("FEN-5", 17), "fenwick-B": ("FEN-3", 41), "fenwick-C": ("FEN-4", 41)}
BEST = {"zip": "zip-A", "fenwick": "fenwick-A"}   # the option each goblin speaks with in the talk
TALK_SEEDS = (*SEEDS, 59, 73)   # short lines are the easiest to slur, so they get two takes more


def jwrite(p, d): pathlib.Path(p).write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")


# ---------------------------------------------------------------- an older and a younger Quebec volunteer
AGES = {"O": ("sixties", "seventies", "eighties", "nineties"), "Y": ("teens", "twenties")}
PITCH = {"O": (75, 190), "Y": (115, 230)}


def seek(out):
    """Common Voice 17 French (CC0, the same copy as quebec_refs.py): the men with a Quebec or Canadian French accent who gave
    an age in AGES. Only the text columns of every file are read first, then the sound of the clips kept. Two to three clean
    clips of one speaker are joined, so the clone hears ten seconds of him and not four."""
    import collections, time
    import pyarrow.parquet as pq
    from huggingface_hub import HfApi, HfFileSystem
    from quebec_refs import REPO, french_parts, is_quebec, is_male, ff_read, measure
    out = pathlib.Path(out); refs = out / "seek"; refs.mkdir(parents=True, exist_ok=True)
    info = HfApi().dataset_info(REPO); card = info.card_data.to_dict() if getattr(info, "card_data", None) else {}
    named = (str(card.get("license") or "") + " " + " ".join(t for t in info.tags or [] if t.startswith("license:"))).lower().strip()
    if named and "cc0" not in named: raise SystemExit(f"{REPO} names a licence other than CC0 ({named})")
    fs = HfFileSystem(); hits = collections.defaultdict(list); seen = collections.Counter(); start = time.time()
    enough = lambda k: len({w for kk, w in hits if kk == k}) >= {"O": 14, "Y": 8}[k]
    for part in french_parts(HfApi().list_repo_files(REPO, repo_type="dataset", revision=info.sha))[:int(os.environ.get("QC_PARTS", "60"))]:
        if time.time() - start > 600 or all(map(enough, AGES)): break
        try:
            with fs.open(f"datasets/{REPO}@{info.sha}/{part}", "rb") as fh:
                pf = pq.ParquetFile(fh); cols = pf.schema_arrow.names
                acc = next(c for c in ("accent", "accents") if c in cols)
                use = [c for c in ("client_id", "path", "sentence", acc, "gender", "age") if c in cols]
                for g in range(pf.num_row_groups):
                    rows = pf.read_row_group(g, columns=use).to_pylist(); want = []
                    for i, r in enumerate(rows):
                        if not is_quebec(r.get(acc)) or (r.get("gender") and not is_male(r["gender"])): continue
                        seen[str(r.get("age"))] += 1
                        k = next((k for k, a in AGES.items() if r.get("age") in a), None)
                        if k and (len(hits[(k, r["client_id"])]) < 6 if (k, r["client_id"]) in hits else not enough(k)): want.append((i, k))
                    if not want: continue
                    audio = pf.read_row_group(g, columns=["audio"]).column("audio").to_pylist()
                    for i, k in want:
                        b = (audio[i] or {}).get("bytes")
                        if b: hits[(k, rows[i]["client_id"])].append(dict(rows[i], accent=rows[i].get(acc), bytes=b))
            print(part, "speakers so far", len(hits), flush=True)
        except Exception as e: print(part, "skipped:", type(e).__name__, str(e)[:200], flush=True)  # noqa: BLE001
    print("Quebec men's clips by age:", dict(seen), flush=True)
    hear = C.asr(); speakers = []
    for (k, who), clips in hits.items():
        clips = clips[:8]
        good = []
        for n, c in enumerate(clips):
            f = refs / f"c-{k}-{who[:8]}-{n}.mp3"; f.write_bytes(c["bytes"]); y = ff_read(f); secs = len(y) / 16000
            f0, snr = measure(y)
            if f0 is None or not 2.5 <= secs <= 12 or snr < 15 or not PITCH[k][0] <= f0 <= PITCH[k][1]: continue
            e = word_error(c["sentence"], hear(f))
            if e <= .15: good.append(dict(f=f, file=pathlib.Path(str(c["path"])).name, text=c["sentence"], age=c["age"], accent=c["accent"], seconds=round(secs, 1), pitch_hz=round(f0), snr_db=round(snr, 1), word_error=round(e, 3)))
        print(k, who[:12], clips[0]["age"], len(clips), "clips,", len(good), "clean", [g["pitch_hz"] for g in good], flush=True)
        good.sort(key=lambda g: (round(g["word_error"], 2), -g["seconds"])); keep = []; tot = 0
        for g in good:
            if len(keep) < 3 and tot + g["seconds"] <= 17: keep.append(g); tot += g["seconds"]
        if keep: speakers.append(dict(kind=k, speaker=who[:12], age=keep[0]["age"], accent=keep[0]["accent"], seconds=round(tot, 1), clips=keep))
    picks = {}
    for k, n in (("O", 2), ("Y", 1)):
        # the most sound first (up to ten seconds), then the oldest (O), then the cleanest
        row = sorted((s for s in speakers if s["kind"] == k), key=lambda s: (-min(10, s["seconds"]), -AGES[k].index(s["age"]), -min(c["snr_db"] for c in s["clips"])))
        for i, s in enumerate(row[:n], 1):
            cid = f"{k}{i}"; a = []
            for c in s["clips"]:   # the dead air at each clip's ends would teach the clone long pauses
                w = c["f"].with_suffix(".wav"); G.ff("-i", str(c["f"]), "-af", TRIM, str(w)); a += ["-i", str(w)]
            m = len(s["clips"]); G.ff(*a, "-filter_complex", "".join(f"[{j}:a]aresample=24000,aformat=channel_layouts=mono,loudnorm=I=-20:TP=-2,aresample=24000,apad=pad_dur=0.35[a{j}];" for j in range(m)) + "".join(f"[a{j}]" for j in range(m)) + f"concat=n={m}:v=0:a=1[o]", "-map", "[o]", "-ar", "24000", str(refs / f"{cid}.wav"))
            end = lambda t: t.strip() if t.strip()[-1:] in ".!?" else t.strip() + "."
            picks[cid] = dict(s, clips=[{x: v for x, v in c.items() if x != "f"} for c in s["clips"]], text=" ".join(end(c["text"]) for c in s["clips"]))
            print(cid, picks[cid], flush=True)
    for f in refs.glob("c-*"): f.unlink()
    jwrite(refs / "seek.json", dict(dataset=REPO, revision=info.sha, license="CC0-1.0 (Mozilla Common Voice)", ages=dict(seen), speakers=len(speakers), picks=picks))


def model():
    import torch
    from qwen_tts import Qwen3TTSModel
    from voices import QWEN_MODEL
    torch.set_num_threads(os.cpu_count() or 4)
    return Qwen3TTSModel.from_pretrained(QWEN_MODEL, device_map="cpu", dtype=torch.float32)


def say(m, text, prompt, seed, wav):
    import torch, soundfile as sf
    from voices import fr_say
    torch.manual_seed(seed); y, sr = m.generate_voice_clone(text=fr_say(text), language="French", voice_clone_prompt=prompt)
    sf.write(str(wav), y[0], sr); print(pathlib.Path(wav).stem, round(len(y[0]) / sr, 1), "s", flush=True)


def clones(out):
    """Each volunteer found reads the reference line (as E to H did on Dec 23)."""
    s = pathlib.Path(out) / "seek"; picks = json.loads((s / "seek.json").read_text())["picks"]
    if not picks: return
    m = model()
    for cid, p in picks.items():
        pr = m.create_voice_clone_prompt(ref_audio=str(s / f"{cid}.wav"), ref_text=p["text"])
        for seed in SEEDS: say(m, G.LINE, pr, seed, s / f"{cid}-take{seed}.wav")


def best(out, inp):
    """The take heard best becomes src-<id>.mp3, the accent the goblin colours are put on."""
    s = pathlib.Path(out) / "seek"; meta = json.loads((s / "seek.json").read_text()); hear = C.asr()
    for cid in meta["picks"]:
        rows = []
        for w in sorted(s.glob(f"{cid}-take*.wav")):
            h = hear(w); rows.append((round(word_error(G.LINE, h), 3), w, h)); print(cid, w.stem, rows[-1][0], h, flush=True)
        ok = [r for r in rows if 9 <= seconds(r[1]) <= 20] or rows
        e, w, h = min(ok, key=lambda r: r[0]); meta["picks"][cid].update(clone_word_error=e, clone_heard=h)
        G.ff("-i", str(w), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-ac", "1", "-b:a", "128k", str(pathlib.Path(inp) / f"src-{cid}.mp3"))
        G.ff("-i", str(s / f"{cid}.wav"), "-ac", "1", "-b:a", "96k", str(s / f"{cid}.mp3"))
    jwrite(s / "seek.json", meta)


# ---------------------------------------------------------------- goblin colours and the goblin's own line
def clips(who): G.CLIPS = [(c, s, t, who, n) for c, s, t, n in CANDS[who]]


def refs(inp, out, who):
    """Mags's own step (the clearer of two strengths), then the goblin's pace."""
    clips(who); C.refs(inp, out); r = pathlib.Path(out) / "refs"
    for f in r.glob("*.mp3"):
        t = f.with_suffix(".tmp.mp3"); G.ff("-i", str(f), "-af", f"atempo={TEMPO[who]}", "-b:a", "128k", str(t)); t.replace(f)
    (r / "refs.json").rename(r / f"refs-{who}.json")


def read(out, who):
    out = pathlib.Path(out); (out / "takes").mkdir(exist_ok=True); m = model()
    for c, *_ in CANDS[who]:
        ref = out / "refs" / f"{c}.mp3"
        if not ref.exists(): print(c, "has no reference"); continue
        pr = m.create_voice_clone_prompt(ref_audio=str(G.wav(ref, out / "takes" / f"ref-{c}.wav", 24000)), ref_text=G.LINE)
        for seed in SEEDS: say(m, LINES[who], pr, seed, out / "takes" / f"{c}-{seed}.wav")


# ---------------------------------------------------------------- what can be measured without ears
def profile(wav):
    """Pitch (10th, 50th, 90th percentile, Hz), seconds, pauses over 0.25 s inside the clip, loudness."""
    import numpy as np
    from quebec_refs import ff_read
    y = ff_read(wav); fr, hop = 640, 160; f0 = []; en = []
    for i in range(0, len(y) - fr, hop):
        s = y[i:i + fr]; e = float(np.sqrt((s ** 2).mean())); en.append(e)
        if e < .02: continue
        s = s - s.mean(); c = np.correlate(s, s, "full")[fr - 1:]; k = 36 + int(np.argmax(c[36:230]))
        if c[k] > .5 * c[0]: f0.append(16000 / k)
    q = np.array(en) < .008; voiced = np.flatnonzero(~q); lead, tail = (voiced[0], len(q) - 1 - voiced[-1]) if len(voiced) else (len(q), 0)
    runs = []; n = 0
    for v in q[lead:len(q) - tail]:
        if v: n += 1
        elif n: runs.append(n * .01); n = 0
    lufs, peak = level(wav)
    return dict(seconds=round(len(y) / 16000, 1), pitch_hz=[round(float(np.percentile(f0, p))) for p in (10, 50, 90)] if f0 else None,
                lead_s=round(lead * .01, 2), tail_s=round(tail * .01, 2), pauses=len([r for r in runs if r > .25]), longest_pause_s=round(max(runs or [0]), 2),
                lufs=lufs, peak_db=peak)


TRIM = "silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.08,areverse,silenceremove=start_periods=1:start_threshold=-46dB:start_silence=0.15,areverse"


def level(wav):
    import subprocess as sp
    log = sp.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(wav), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, timeout=120).stderr
    lufs, peak = (re.findall(x, log) for x in (r"I:\s+(-?[\d.]+) LUFS", r"Peak:\s+(-?[\d.]+) dBFS"))
    return float(lufs[-1]) if lufs else None, float(peak[-1]) if peak else None


def loud(src, dst, want=-16.0):
    """One plain gain to -16 LUFS and a limiter (loudnorm's single pass moved the level inside these short clips)."""
    gain = want - (level(src)[0] or want)
    for _ in range(2):   # the limiter takes a little off a peaky voice; the second pass gives it back
        G.ff("-i", str(src), "-af", f"volume={gain:.2f}dB,aresample=44100,alimiter=limit=0.8:level=disabled", "-ac", "1", "-b:a", "128k", str(dst))
        gain += want - (level(dst)[0] or want)
    return dst


def master(src, dst):
    """Silence off both ends, then the level. Two steps: in one chain ffmpeg can hang after silenceremove."""
    t = pathlib.Path(str(dst) + ".trim.wav"); G.ff("-i", str(src), "-af", TRIM, str(t)); loud(t, dst); t.unlink(); return dst


def judges():
    """(naturalness estimate, voice print), each None when its model can't load. UTMOS learned on English: a rough guide."""
    mos = enc = None
    try:
        import torch, librosa
        m = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True)
        def mos(w): return round(float(m(torch.from_numpy(librosa.load(str(w), sr=16000, mono=True)[0]).unsqueeze(0), 16000)), 2)
    except Exception as e: print("no naturalness estimate:", e)  # noqa: BLE001
    try:
        from resemblyzer import VoiceEncoder, preprocess_wav
        ve = VoiceEncoder("cpu")
        def enc(w): return ve.embed_utterance(preprocess_wav(str(w)))
    except Exception as e: print("no voice likeness check:", e)  # noqa: BLE001
    return mos, enc


def report(out):
    from voices import VOICE_DIR
    out = pathlib.Path(out); (out / "mp3").mkdir(exist_ok=True); hear = C.asr(); mos, enc = judges(); rows = []; prints = {}
    if enc: prints = {a: enc(VOICE_DIR / "fr" / f"{a}.mp3") for a in ("grix", "mags")}
    for who, cands in CANDS.items():
        n = len(LINES[who].split()); lo, hi = RATE[who]
        for cid, acc, col, name in cands:
            takes = []
            for w in sorted((out / "takes").glob(f"{cid}-*.wav")):
                f = master(w, out / "mp3" / f"{w.stem}.mp3"); h = hear(f); p = profile(f)
                takes.append(dict(take=w.stem, heard=h, word_error=round(word_error(LINES[who], h), 3), words_per_second=round(n / p["seconds"], 2), naturalness=mos(f) if mos else None, **p))
            if not takes: continue
            b = min(takes, key=lambda t: (not lo <= t["words_per_second"] <= hi, t["word_error"], -(t["naturalness"] or 0)))
            if enc: prints[cid] = enc(out / "mp3" / f"{b['take']}.mp3")
            rows.append(dict(option=cid, goblin=who, name=name, accent=acc, colour=col, best=b, others=[t for t in takes if t is not b]))
    like = {a: {b: round(float(prints[a] @ prints[b]), 2) for b in prints if b != a} for a in prints}
    jwrite(out / "report.json", dict(lines=LINES, options=rows, likeness=like))
    for r in rows:
        b = r["best"]; print(f"{r['option']} {r['name']} ({r['accent']} in {r['colour']}): {b['take']} errors {b['word_error']:.0%} nat {b['naturalness']} pitch {b['pitch_hz']} {b['words_per_second']} w/s {b['seconds']} s pauses {b['pauses']}/{b['longest_pause_s']}\n   heard: {b['heard']}\n   other takes: {[(t['take'], t['word_error'], t['naturalness'], t['words_per_second']) for t in r['others']]}")
    print("likeness", json.dumps(like))


# ---------------------------------------------------------------- the picked options and the four goblins together
def talk(out):
    """Every line of TALK, five takes (OUT/refs holds the picked candidates' references from the first run)."""
    from voices import VOICE_DIR
    out = pathlib.Path(out); t = out / "talk"; t.mkdir(parents=True, exist_ok=True); m = model(); pr = {}
    for i, (who, text) in enumerate(TALK):
        if who not in pr:
            ref = out / "refs" / f"{PICKS[BEST[who]][0]}.mp3" if who in BEST else VOICE_DIR / "fr" / f"{who}.mp3"
            pr[who] = m.create_voice_clone_prompt(ref_audio=str(G.wav(ref, t / f"ref-{who}.wav", 24000)), ref_text=G.LINE)
        for seed in TALK_SEEDS: say(m, text, pr[who], seed, t / f"{i}-{who}-{seed}.wav")


def finish(out):
    out = pathlib.Path(out); t = out / "talk"; hear = C.asr(); done = out / "final"; done.mkdir(exist_ok=True); rows = []; log = {}
    for opt, (cid, seed) in PICKS.items():
        who = opt.rsplit("-", 1)[0]; f = done / f"{opt}.mp3"; f.write_bytes((out / "mp3" / f"{cid}-{seed}.mp3").read_bytes())
        h = hear(f); log[opt] = dict(candidate=cid, take=seed, heard=h, word_error=round(word_error(LINES[who], h), 3), **profile(f))
    used = []
    for i, (who, text) in enumerate(TALK):
        takes = []
        for w in sorted(t.glob(f"{i}-{who}-*.wav")):
            f = master(w, t / f"{w.stem}.mp3"); h = hear(f); p = profile(f); r = len(text.split()) / max(.1, p["seconds"])
            takes.append(dict(f=f, who=who, text=text, heard=h, word_error=round(word_error(text, h), 3), ok=1.4 <= r <= 5.2, words_per_second=round(r, 2), **p))
        b = min(takes, key=lambda x: (not x["ok"], x["word_error"], abs(x["words_per_second"] - 3))); used.append(b.pop("f")); rows.append(b)
    a = []
    for f in used: a += ["-i", str(f)]
    n = len(used); G.ff(*a, "-filter_complex", "".join(f"[{j}:a]aresample=44100,apad=pad_dur={0.28 if j < n - 1 else 0.4}[a{j}];" for j in range(n)) + "".join(f"[a{j}]" for j in range(n)) + f"concat=n={n}:v=0:a=1[o]", "-map", "[o]", str(t / "all.wav")); loud(t / "all.wav", done / "four-goblins.mp3")
    h = hear(done / "four-goblins.mp3"); whole = " ".join(x for _, x in TALK)
    log["four-goblins"] = dict(heard=h, word_error=round(word_error(whole, h), 3), lines=rows, **profile(done / "four-goblins.mp3"))
    jwrite(out / "final.json", log); print(json.dumps(log, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "phase": print("finish" if PICKS else "candidates")
    elif a[0] == "convert": clips(a[3]); C.convert(a[1], a[2])
    else: dict(seek=seek, clones=clones, best=best, refs=refs, read=read, report=report, talk=talk, finish=finish)[a[0]](*a[1:])
