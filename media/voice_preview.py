"""Voice previews: narrate episode plans with their anchor's voice, no video.

    python voice_preview.py OUT_DIR plan1/episode.json [plan2/episode.json ...]

Writes one <kind>-<anchor>.wav and .mp3 per plan (scenes joined with the renderer's short pauses), and
voice-report.json with each clip's length, speaking rate and median pitch, so the voices can be compared and
checked without rendering an episode. Set RHUBARB to the Rhubarb binary to also count the mouth shapes it finds
in the goblin voice and in the plain voice (lip sync check), and ASR_MODEL to a faster-whisper model name (for
example base.en) to measure how many words speech recognition gets wrong in each (clarity check)."""
import re
import json, os, pathlib, subprocess as sp, sys, tempfile, wave
import numpy as np
import voices

def read(path):
    raw = sp.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", "24000", "-"])
    return np.frombuffer(raw, np.float32), 24000

def median_pitch(x, sr):
    """Median voiced F0 in Hz (autocorrelation over 40 ms frames)."""
    f0, n = [], int(0.04 * sr)
    for i in range(0, len(x) - n, n // 2):
        fr = x[i:i + n] - x[i:i + n].mean()
        if np.sqrt((fr ** 2).mean()) < 0.02: continue
        ac = np.correlate(fr, fr, "full")[n - 1:]
        lo, hi = int(sr / 500), int(sr / 70)
        k = lo + int(np.argmax(ac[lo:hi]))
        if ac[k] > 0.35 * ac[0]: f0.append(sr / k)
    return round(float(np.median(f0)), 1) if f0 else None

def rhubarb_shapes(wav, text):
    exe = os.environ.get("RHUBARB")
    if not exe: return None
    with tempfile.TemporaryDirectory() as td:
        w16, dlg = pathlib.Path(td) / "v.wav", pathlib.Path(td) / "d.txt"
        sp.run(["ffmpeg", "-y", "-v", "error", "-i", str(wav), "-ar", "16000", "-ac", "1", str(w16)], check=True)
        dlg.write_text(text)
        cues = json.loads(sp.check_output([exe, "-q", "-f", "json", "--dialogFile", str(dlg), str(w16)]))["mouthCues"]
    return [(round(c["start"], 2), c["value"]) for c in cues]

def _norm(text):
    text = text.lower().replace(" percent", "%").replace("one hundred", "100").replace("twenty four", "24")
    return re.findall(r"[a-z0-9%']+", text)
def word_error(ref, hyp):
    """Word error rate (edit distance over words), 0 = perfect."""
    r, h = _norm(ref), _norm(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
    return round(d[len(h)] / max(1, len(r)), 3)
_asr = None
def transcribe(wav):
    global _asr
    name = os.environ.get("ASR_MODEL")
    if not name: return None
    if _asr is None:
        from faster_whisper import WhisperModel
        _asr = WhisperModel(name, device="cpu", compute_type="int8")
    segments, _ = _asr.transcribe(str(wav), language="en", beam_size=1)
    return " ".join(s.text.strip() for s in segments)

def preview(plan, out):
    ep = json.loads(pathlib.Path(plan).read_text())
    anchor = ep.get("anchor") or voices.anchor_for(ep["kind"])
    lines = [s["voice"] for s in ep["scenes"]] + [ep.get("cta") or voices.SIGN_OFF[anchor]]
    os.environ["GOLDCANDLE_KEEP_DRY"] = "1"
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td); wet, dry = [], []
        for i, line in enumerate(lines):
            txt, wav = td / f"{i}.txt", td / f"{i}.wav"
            txt.write_text(line, encoding="utf-8")
            engine = voices.say(txt, wav, anchor)
            if not engine: raise SystemExit("no neural voice available (set KOKORO_MODEL/KOKORO_VOICES or PIPER_VOICE)")
            wet.append(read(wav)[0]); dry.append(read(wav.with_name(wav.stem + ".dry.wav"))[0])
        gap = np.zeros(int(0.35 * 24000), np.float32)
        def join(parts): return np.concatenate([np.concatenate([p, gap]) for p in parts])
        stem = out / f"{ep['kind']}-{anchor}"
        for x, path in ((join(wet), stem.with_suffix(".wav")), (join(dry), td / "dry.wav")):
            with wave.open(str(path), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000)
                w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
        sp.run(["ffmpeg", "-y", "-v", "error", "-i", str(stem.with_suffix(".wav")), "-b:a", "96k", str(stem.with_suffix(".mp3"))], check=True)
        x, sr = read(stem.with_suffix(".wav")); d, _ = read(td / "dry.wav")
        text = " ".join(lines); seconds = len(x) / sr
        row = dict(file=stem.with_suffix(".mp3").name, kind=ep["kind"], anchor=anchor, engine=engine,
                   base_voice=" + ".join(f"{v} {w:.0%}" for v, w in voices.PROFILES[anchor]["kokoro"]) if engine.startswith("kokoro") else os.environ.get("PIPER_VOICE"),
                   seconds=round(seconds, 1), words=len(text.split()), words_per_second=round(len(text.split()) / seconds, 2),
                   pitch_hz=median_pitch(x, sr), plain_voice_pitch_hz=median_pitch(d, sr), script=lines)
        wet_cues, dry_cues = rhubarb_shapes(stem.with_suffix(".wav"), text), rhubarb_shapes(td / "dry.wav", text)
        if wet_cues is not None:
            row["lip_sync"] = dict(mouth_cues=len(wet_cues), plain_voice_mouth_cues=len(dry_cues),
                                   shapes=sorted({v for _, v in wet_cues}), plain_voice_shapes=sorted({v for _, v in dry_cues}))
        heard, heard_plain = transcribe(stem.with_suffix(".wav")), transcribe(td / "dry.wav")
        if heard is not None:
            row["clarity"] = dict(word_error=word_error(text, heard), plain_voice_word_error=word_error(text, heard_plain), heard=heard)
    return row

if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
    report = [preview(p, out) for p in sys.argv[2:]]
    (out / "voice-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    for r in report: print(json.dumps({k: v for k, v in r.items() if k != "script"}))
