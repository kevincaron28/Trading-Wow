"""Quebec French reference clips for the French host's voice (Semaine en Or, media/french.py).

Kevin, Dec 23: "render voices quebecois if possible", then, after the Qwen3-TTS VoiceDesign voices: "love rhe voices but
they all have a french france accent". VoiceDesign can't be told an accent reliably; a voice clone takes the accent of its
reference clip. So the clone needs a real Quebec French reference, and it has to be free to use:

  Source: the Hugging Face dataset tontate/f5-tts-quebec-french-finetune, Mozilla Common Voice French clips whose speakers
  tagged their accent Québécois or Canadien, trimmed to 24 kHz mono. Common Voice is CC0 (public domain). This script
  stops if the dataset card doesn't say CC0, and writes where every picked clip came from (refs.json).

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
import concurrent.futures as cf, csv, io, json, os, pathlib, random, re, subprocess as sp, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from voice_options_fr import word_error  # noqa: E402

REPO = "tontate/f5-tts-quebec-french-finetune"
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


def find_list(files):
    """The dataset's clip list: a csv/tsv/txt file with a header naming the audio file and its text."""
    cands = [f for f in files if re.search(r"\.(csv|tsv|txt)$", f) and not f.lower().startswith("readme")]
    return sorted(cands, key=lambda f: ("metadata" not in f.lower(), len(f)))


def rows_of(text):
    """(audio path, transcript) pairs from a list in any of the usual layouts (comma, tab or pipe)."""
    first = text.splitlines()[0]
    delim = "|" if first.count("|") else "\t" if first.count("\t") else ","
    rd = csv.reader(io.StringIO(text), delimiter=delim); head = [h.strip().lower() for h in next(rd)]
    ai = next((i for i, h in enumerate(head) if h in ("audio_file", "audio", "path", "file", "filename", "wav")), 0)
    ti = next((i for i, h in enumerate(head) if h in ("text", "sentence", "transcript", "transcription")), 1)
    return [(r[ai].strip(), r[ti].strip()) for r in rd if len(r) > max(ai, ti) and r[ai].strip() and r[ti].strip()]


def main(out):
    from huggingface_hub import HfApi, hf_hub_download
    out = pathlib.Path(out); refs = out / "refs"; clips = out / "qc-clips"; refs.mkdir(parents=True, exist_ok=True); clips.mkdir(exist_ok=True)
    api = HfApi(); info = api.dataset_info(REPO)
    card = info.card_data.to_dict() if getattr(info, "card_data", None) else {}
    lic = card.get("license") or ""; lic = " ".join(lic) if isinstance(lic, list) else str(lic)
    tags = [t for t in (info.tags or []) if t.startswith("license:")]
    print("dataset", REPO, "revision", info.sha, "license", lic, tags, flush=True)
    if "cc0" not in (lic + " " + " ".join(tags)).lower():
        raise SystemExit(f"{REPO} does not say CC0 (license: {lic or tags or 'none'}); no reference clip is used")
    files = api.list_repo_files(REPO, repo_type="dataset", revision=info.sha)
    wavs = {f for f in files if f.lower().endswith((".wav", ".mp3", ".flac"))}
    lists = find_list(files)
    if not lists: raise SystemExit("no clip list in the dataset")
    pairs = []
    for lf in lists[:3]:
        p = hf_hub_download(REPO, lf, repo_type="dataset", revision=info.sha)
        got = rows_of(pathlib.Path(p).read_text(encoding="utf-8", errors="replace"))
        # match each row's audio name to a file that really exists (the list may give a bare name or another folder)
        by_name = {pathlib.Path(w).name: w for w in wavs}
        pairs = [(by_name.get(pathlib.Path(a).name), t) for a, t in got]; pairs = [(a, t) for a, t in pairs if a]
        print("list", lf, len(got), "rows,", len(pairs), "with audio", flush=True)
        if pairs: break
    if not pairs: raise SystemExit("no clip in the list has its audio file")
    random.Random(SEED).shuffle(pairs); pairs = pairs[:DRAW]

    def fetch(pair):
        try: return pair, hf_hub_download(REPO, pair[0], repo_type="dataset", revision=info.sha)
        except Exception as e: print("skip", pair[0], e); return pair, None
    with cf.ThreadPoolExecutor(8) as ex: got = [g for g in ex.map(fetch, pairs) if g[1]]
    from faster_whisper import WhisperModel
    asr = WhisperModel(os.environ.get("ASR_MODEL", "small"), device="cpu", compute_type="int8")
    keep = []
    for (name, text), path in got:
        y = ff_read(path); secs = len(y) / 16000
        if not 4.0 <= secs <= 12.0: continue
        f0, snr = measure(y)
        if f0 is None or not 80 <= f0 <= 175 or snr < 15: continue
        heard = " ".join(s.text for s in asr.transcribe(str(path), language="fr")[0]).strip()
        we = word_error(text, heard)
        if we > 0.15: continue
        keep.append(dict(file=name, text=text, path=path, seconds=round(secs, 1), pitch_hz=round(f0), snr_db=round(snr, 1),
                         word_error=round(we, 3), words_per_second=round(len(text.split()) / secs, 2)))
    print(len(keep), "clean Quebec clips of", len(got), flush=True)
    picks = {}
    for sid, (lo, hi), want in SLOTS:
        band = [k for k in keep if lo <= k["pitch_hz"] < hi]
        if not band: print("no clip for", sid); continue
        # cleanest first, then the pace that fits the goblin, then a longer clip (more of the voice for the clone)
        band.sort(key=lambda k: (-round(k["snr_db"] / 5), -k["words_per_second"] if want == "fast" else k["words_per_second"], -k["seconds"]))
        k = band[0]; dst = refs / f"{sid}.wav"
        sp.run(["ffmpeg", "-y", "-v", "error", "-i", k["path"], "-ar", "24000", "-ac", "1", str(dst)], check=True)
        picks[sid] = {x: v for x, v in k.items() if x != "path"}; picks[sid]["ref"] = dst.name
        print(sid, picks[sid], flush=True)
    meta = dict(dataset=REPO, revision=info.sha, license=lic or tags, source="Mozilla Common Voice French, accent Québécois/Canadien",
                drawn=len(pairs), clean=len(keep), picks=picks)
    (refs / "refs.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
