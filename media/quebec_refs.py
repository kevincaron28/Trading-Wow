"""Quebec French reference clips for the French host's voice (Semaine en Or, media/french.py).

Kevin, Dec 23: "render voices quebecois if possible", then, after the Qwen3-TTS VoiceDesign voices: "love rhe voices but
they all have a french france accent". VoiceDesign can't be told an accent reliably; a voice clone takes the accent of its
reference clip. So the clone needs a real Quebec French reference, and it has to be free to use:

  Source: Mozilla Common Voice 17.0 French (the Hugging Face copy fixie-ai/common_voice_17_0, one parquet file of its
  validation clips), only clips whose speaker described their accent as Quebec or Canadian French and their gender as male.
  Common Voice is CC0 (public domain). This script stops if the dataset card doesn't say CC0, and writes where every
  picked clip came from (refs.json). (The first source tried, tontate/f5-tts-quebec-french-finetune, is gone.)

What it does (on a GitHub runner, never on Kevin's PC): reads the dataset's list of clips, draws a few hundred at random
(fixed seed), and keeps only clean ones: 4 to 12 s, a man's speaking pitch, little background noise, and a French speech
recogniser that hears the clip's own text back almost word for word. Then it picks one clip per goblin by pitch and pace:

  G  Contremaître de Baie-du-Butin   lowest voice (the gruff dock boss)
  H  Conteur de la taverne           low and unhurried (the storyteller)
  E  Marchand de Cabestan            middle and quick (the sly trader)
  F  Gouailleur de Gadgetzan         highest and fastest (the young hustler)

Each pick must also sound unlike the others (a different pitch band), so the four don't come from one speaker.
Every reference is a volunteer's donated recording; the clone reads our own words in that voice. Nothing posts.

Usage: python quebec_refs.py OUT  (writes OUT/refs/<id>.wav and OUT/refs/refs.json)
"""
from __future__ import annotations
import json, os, pathlib, random, re, subprocess as sp, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from voice_options_fr import word_error  # noqa: E402

DRAW = int(os.environ.get("QC_DRAW", "500"))
SEED = 2312
# (id, pitch band in Hz, what we want inside it): bands do not overlap, so the four picks are four different voices.
SLOTS = [("G", (80, 108), "slow"), ("H", (108, 124), "slow"), ("E", (124, 142), "fast"), ("F", (142, 175), "fast")]


def ff_read(path, sr=16000):
    import numpy as np
    raw = sp.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"])
    return np.frombuffer(raw, np.float32).copy()


def measure(y, sr=16000):
    """(median pitch Hz, signal-to-noise dB): autocorrelation pitch on voiced frames; loud vs quiet frame energy."""
    import numpy as np
    fr, hop = 640, 320; f0, en = [], []
    for i in range(0, len(y) - fr, hop):
        s = y[i:i + fr]; e = float(np.sqrt(np.mean(s ** 2))); en.append(e)
        if e < 0.02: continue
        s = s - s.mean(); c = np.correlate(s, s, "full")[fr - 1:]
        lo, hi = sr // 400, sr // 60; k = lo + int(np.argmax(c[lo:hi]))
        if c[k] > 0.4 * c[0]: f0.append(sr / k)
    if len(f0) < 20 or not en: return None, None
    en = np.array(en) + 1e-6
    return float(np.median(f0)), float(20 * np.log10(np.percentile(en, 90) / np.percentile(en, 10)))


REPO = "fixie-ai/common_voice_17_0"
# the French parquet files, validation first (smaller), then test and train; found from the copy's file list, not hard-coded
SPLITS = ("validation", "test", "train")


def french_parts(files):
    out = [f for f in files if f.endswith(".parquet") and re.match(r"(data/)?fr[/_-]", f)]
    rank = lambda f: (next((i for i, sp_ in enumerate(SPLITS) if sp_ in f), 9), f)
    return sorted(out, key=rank)
QUEBEC = re.compile(r"qu[ée]b|canad|acadi|joual", re.I)


def is_quebec(accent):
    return bool(accent) and bool(QUEBEC.search(str(accent)))


def is_male(gender):
    return str(gender or "").lower().startswith("male")


def main(out):
    import pyarrow.parquet as pq
    from huggingface_hub import HfApi, hf_hub_download
    out = pathlib.Path(out); refs = out / "refs"; clips = out / "qc-clips"; refs.mkdir(parents=True, exist_ok=True); clips.mkdir(exist_ok=True)
    info = HfApi().dataset_info(REPO)
    card = info.card_data.to_dict() if getattr(info, "card_data", None) else {}
    lic = card.get("license") or ""; lic = " ".join(lic) if isinstance(lic, list) else str(lic)
    tags = [t for t in (info.tags or []) if t.startswith("license:")]
    print("dataset", REPO, "revision", info.sha, "license", lic, tags, flush=True)
    # Mozilla releases Common Voice under CC0 (public domain). This copy's card names no licence; if it ever names one
    # that isn't CC0, nothing from it is used.
    named = (lic + " " + " ".join(tags)).lower().strip()
    if named and "cc0" not in named:
        raise SystemExit(f"{REPO} names a licence other than CC0 ({lic or tags}); no reference clip is used")
    lic = lic or "CC0-1.0 (Mozilla Common Voice)"
    parts = french_parts(HfApi().list_repo_files(REPO, repo_type="dataset", revision=info.sha))
    print("French parquet files:", parts[:6], "...", len(parts), flush=True)
    if not parts: raise SystemExit("no French parquet file in " + REPO)
    cands = []; used_parts = []
    for part in parts[:int(os.environ.get("QC_PARTS", "6"))]:
        used_parts.append(part)
        f = hf_hub_download(REPO, part, repo_type="dataset", revision=info.sha)
        t = pq.read_table(f); cols = t.column_names; print(part, t.num_rows, "rows, columns", cols, flush=True)
        acc = next(c for c in ("accent", "accents") if c in cols)
        rows = t.select([c for c in ("client_id", "path", "sentence", acc, "gender", "age") if c in cols]).to_pylist()
        # gender only where the copy has it (the pitch bands below keep to men's voices either way)
        keep_i = [i for i, r in enumerate(rows) if is_quebec(r.get(acc)) and ("gender" not in cols or is_male(r.get("gender")))]
        print(part, len(keep_i), "clips by men with a Quebec or Canadian French accent", flush=True)
        audio = t.column("audio").to_pylist() if "audio" in cols else None
        for i in keep_i:
            a = audio[i] if audio else None; b = a.get("bytes") if isinstance(a, dict) else None
            if not b: continue
            dst = clips / f"{len(cands):04d}.mp3"; dst.write_bytes(b)
            cands.append(dict(rows[i], accent=rows[i].get(acc), clip=str(dst)))
        if len(cands) >= DRAW and not os.environ.get("QC_ONLY"): break
    if not cands: raise SystemExit("no Quebec clip found")
    random.Random(SEED).shuffle(cands); cands = cands[:DRAW]
    from faster_whisper import WhisperModel
    asr = WhisperModel(os.environ.get("ASR_MODEL", "small"), device="cpu", compute_type="int8")
    keep = []
    for c in cands:
        y = ff_read(c["clip"]); secs = len(y) / 16000
        if not 3.5 <= secs <= 12.0: continue
        f0, snr = measure(y)
        if f0 is None or not 80 <= f0 <= 175 or snr < 15: continue
        heard = " ".join(x.text for x in asr.transcribe(c["clip"], language="fr")[0]).strip()
        we = word_error(c["sentence"], heard)
        if we > 0.15: continue
        keep.append(dict(file=pathlib.Path(str(c.get("path"))).name, speaker=str(c.get("client_id", ""))[:12], accent=c["accent"],
                         text=c["sentence"], path=c["clip"], seconds=round(secs, 1), pitch_hz=round(f0), snr_db=round(snr, 1),
                         word_error=round(we, 3), words_per_second=round(len(c["sentence"].split()) / secs, 2)))
    print(len(keep), "clean Quebec clips of", len(cands), "; speakers:", len({k["speaker"] for k in keep}), flush=True)
    picks, used = {}, set()
    only = set(filter(None, os.environ.get("QC_ONLY", "").split(",")))   # fill only these goblins (a wider second search)
    for sid, (lo, hi), want in SLOTS:
        if only and sid not in only: continue
        band = [k for k in keep if lo <= k["pitch_hz"] < hi and k["speaker"] not in used]   # four different people
        if not band: print("no clip for", sid); continue
        # cleanest first, then the pace that fits the goblin, then a longer clip (more of the voice for the clone)
        band.sort(key=lambda k: (-round(k["snr_db"] / 5), -k["words_per_second"] if want == "fast" else k["words_per_second"], -k["seconds"]))
        k = band[0]; used.add(k["speaker"]); dst = refs / f"{sid}.wav"
        sp.run(["ffmpeg", "-y", "-v", "error", "-i", k["path"], "-ar", "24000", "-ac", "1", str(dst)], check=True)
        picks[sid] = {x: v for x, v in k.items() if x != "path"}; picks[sid]["ref"] = dst.name
        print(sid, picks[sid], flush=True)
    if not picks: raise SystemExit("no clean Quebec clip in any pitch band")
    meta = dict(dataset=REPO, revision=info.sha, files=used_parts, license=lic or tags,
                source="Mozilla Common Voice 17.0 French, speakers who gave a Quebec or Canadian French accent",
                drawn=len(cands), clean=len(keep), picks=picks)
    (refs / "refs.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
