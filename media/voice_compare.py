"""Before/after samples of the four anchor voices (Kevin, Dec 22: "refine voices before the podcast we need to make better
less robot"). About 10 seconds per anchor per engine, the same line for every engine, so they can be heard side by side.

Engines (all free, all run on a GitHub runner's CPU, licences that allow a monetized channel):
  now        today's voice: Kokoro blend + rubberband pitch and formant shift + EQ (media/voices.say).
  natural    the same Kokoro blend with no pitch or formant shift (the shift is the main source of the "robot" edge),
             spoken one phrase at a time with real pauses between phrases, at each anchor's speed, light EQ only.
  chatterbox Chatterbox-Turbo (Resemble AI, MIT), a newer, more expressive model. Each anchor is cloned from a 12 s
             reference spoken in today's voice, so Grix still sounds like Grix. Turbo reads tags like [chuckle].
             Every Chatterbox clip carries Resemble's inaudible PerTh watermark.
  qwen       Qwen3-TTS 1.7B VoiceDesign (Apache-2.0): a voice made from a written description of each goblin.

Usage: python voice_compare.py OUT --engine now|natural|chatterbox|qwen   (run once per engine; heavy engines in their own
virtual environment), then python voice_compare.py OUT --report to score every clip (speech recognition word errors with
faster-whisper, and a UTMOS naturalness estimate from 1 to 5 when SpeechMOS is installed) and write the MP3s.
Nothing here posts anywhere.
"""
from __future__ import annotations
import argparse, json, os, pathlib, re, subprocess as sp, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import voices  # noqa: E402

# One in-character line per anchor, about 10 s. Sample figures only, never from the market feed.
LINES = {
    "grix": "Heh. Welcome back to GoldCandle Weekly, traders. Big week on the floor. Black Lotus jumped forty percent, "
            "and the GoldCandle one hundred closed the week up six percent.",
    "zip": "Whoa, boss, look at the wall! Arcanite Bar more than doubled this week, now forty two gold. "
           "That's the biggest jump on the whole board!",
    "mags": "Alright, raiders, listen up. Flask of the Titans fell twelve percent this week, so the guild bank "
            "goes a little further before raid night.",
    "fenwick": "Ah, a letter from Blizzard. In my day, we read these by candlelight. This week brings a set of "
               "hotfixes, and the mage changes are now live.",
}
# Spoken once in today's voice as the clone reference for Chatterbox (longer than its 5 s minimum, under its 15 s cap).
REFERENCE = {
    "grix": "Good evening, goblins, I'm Grix, and this is GoldCandle. The coin is flowing, the lanterns are lit in Booty "
            "Bay, and I have the whole week's prices right here on my desk.",
    "zip": "Zip here on the alert wall! Lights are blinking everywhere, boss! I watch every price on the board, all day "
           "and all night, and I shout the moment something moves!",
    "mags": "Mags at the raid desk. I keep the guild bank honest. Flasks, elixirs, potions and food, I count them all "
            "before raid night, so nobody walks into the fire empty handed.",
    "fenwick": "Fenwick at the news desk, where are my spectacles. I have read every letter from Blizzard since the "
               "very first one, and I shall read you this week's, slowly and properly.",
}
# Chatterbox-Turbo reads a few non-speech tags; only Grix's "Heh." becomes one.
TAGGED = {"grix": lambda t: t.replace("Heh.", "[chuckle]")}
# Qwen3-TTS VoiceDesign descriptions (English, original characters).
DESIGN = {
    "grix": "A sly, smug goblin merchant hosting a market show. Adult male, slightly nasal and a little raspy, quick and "
            "witty, a grin in his voice, warm showman energy, natural conversational rhythm.",
    "zip": "A young, wired goblin reporter. Male, high and bright, fast and excited, short breathless bursts, "
           "genuinely thrilled, natural and human, not cartoonish.",
    "mags": "A calm, stocky goblin raid leader. Adult male, deep and warm with a little gravel, steady practical pace, "
            "friendly and confident, natural speech.",
    "fenwick": "An ancient goblin scholar reading the news. Elderly British man, dry and gentle, slow and measured, "
               "a little creaky, absent-minded but kind, natural speech.",
}
ANCHORS = list(LINES)
# Phrase pauses for "natural": after a comma-like break, after a sentence.
PAUSE_COMMA, PAUSE_STOP = 0.18, 0.42


def ff(*args):
    sp.run(["ffmpeg", "-y", "-v", "error", *args], check=True, timeout=300)


def clip(out, anchor, engine):
    return pathlib.Path(out) / "wav" / f"{anchor}-{engine}.wav"


# ------------------------------------------------------------------------------------------------------ engines
def make_now(text, wav, anchor):
    txt = wav.with_suffix(".txt"); txt.write_text(text, encoding="utf-8")
    try:
        if not voices.say(txt, wav, anchor): raise RuntimeError("no neural voice (KOKORO_MODEL / PIPER_VOICE unset)")
    finally:
        txt.unlink(missing_ok=True)


def phrases(text):
    """Split at sentence ends and commas into (phrase, pause after) pairs."""
    out = []
    for sent in re.split(r"(?<=[.!?])\s+", text.strip()):
        bits = [b.strip() for b in re.split(r"(?<=,)\s+", sent) if b.strip()]
        for i, b in enumerate(bits): out.append((b, PAUSE_STOP if i == len(bits) - 1 else PAUSE_COMMA))
    return out


_kk = None
def make_natural(text, wav, anchor):
    """Kokoro, no pitch or formant shift, phrase by phrase with real pauses. Character comes from the voice blend,
    the speed and a light EQ only."""
    import numpy as np, soundfile as sf
    global _kk
    if _kk is None:
        from kokoro_onnx import Kokoro
        _kk = Kokoro(os.environ["KOKORO_MODEL"], os.environ["KOKORO_VOICES"])
    k = _kk; p = voices.PROFILES[anchor]
    style = sum(w * k.get_voice_style(v) for v, w in p["kokoro"])
    parts, sr = [], 24000
    for ph, pause in phrases(text):
        x, sr = k.create(ph, voice=style, speed=p["speed"], lang="en-us")
        x = np.asarray(x, np.float32)
        on = np.where(np.abs(x) > 0.01)[0]                       # trim the model's own edge silence
        if len(on): x = x[max(0, on[0] - int(.02 * sr)): on[-1] + int(.06 * sr)]
        parts += [x, np.zeros(int(pause * sr), np.float32)]
    dry = wav.with_suffix(".dry.wav"); sf.write(str(dry), np.concatenate(parts[:-1]), sr)
    ff("-i", str(dry), "-af", f"{p['fx']},alimiter=limit=0.89:level=disabled", "-ar", "48000", "-ac", "2", str(wav))
    dry.unlink(missing_ok=True)


_cb = None
def make_chatterbox(text, wav, anchor, out):
    global _cb
    import torch, torchaudio as ta
    from huggingface_hub import snapshot_download
    from chatterbox.tts_turbo import ChatterboxTurboTTS
    torch.set_num_threads(os.cpu_count() or 4)
    if _cb is None:
        # Public weights; from_pretrained asks for a Hugging Face login, so download anonymously and load locally.
        path = snapshot_download("ResembleAI/chatterbox-turbo", token=False,
                                 allow_patterns=["*.safetensors", "*.json", "*.txt", "*.pt", "*.model"])
        _cb = ChatterboxTurboTTS.from_local(path, "cpu")
    ref = pathlib.Path(out) / "wav" / f"{anchor}-reference.wav"
    if not ref.exists(): raise RuntimeError(f"run --engine now first: {ref} is the clone reference")
    y = _cb.generate(TAGGED.get(anchor, lambda t: t)(text), audio_prompt_path=str(ref))
    tmp = wav.with_suffix(".raw.wav"); ta.save(str(tmp), y, _cb.sr)
    ff("-i", str(tmp), "-ar", "48000", "-ac", "2", str(wav)); tmp.unlink(missing_ok=True)


_qw = None
def make_qwen(text, wav, anchor):
    global _qw
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(os.cpu_count() or 4)
    if _qw is None:
        _qw = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.float32)
    wavs, sr = _qw.generate_voice_design(text=text, language="English", instruct=DESIGN[anchor])
    tmp = wav.with_suffix(".raw.wav"); sf.write(str(tmp), wavs[0], sr)
    ff("-i", str(tmp), "-ar", "48000", "-ac", "2", str(wav)); tmp.unlink(missing_ok=True)


def run(out, engine):
    (pathlib.Path(out) / "wav").mkdir(parents=True, exist_ok=True)
    log = {}
    for a in ANCHORS:
        t0 = time.time(); w = clip(out, a, engine)
        try:
            if engine == "now":
                make_now(LINES[a], w, a); make_now(REFERENCE[a], clip(out, a, "reference"), a)
            elif engine == "natural": make_natural(LINES[a], w, a)
            elif engine == "chatterbox": make_chatterbox(LINES[a], w, a, out)
            elif engine == "qwen": make_qwen(LINES[a], w, a)
            log[a] = dict(ok=True, seconds_to_make=round(time.time() - t0, 1))
        except Exception as e:  # one engine failing must not hide the others
            log[a] = dict(ok=False, error=f"{type(e).__name__}: {e}"[:400])
        print(engine, a, log[a], flush=True)
    (pathlib.Path(out) / f"make-{engine}.json").write_text(json.dumps(log, indent=1))


# ------------------------------------------------------------------------------------------------------ report
def seconds(wav):
    return float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)]))


def words(t): return re.findall(r"[a-z0-9']+", t.lower().replace("[chuckle]", ""))


def word_error(ref, hyp):
    r, h = words(ref), words(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
    return d[len(h)] / max(1, len(r))


def report(out):
    out = pathlib.Path(out); rows = []
    asr = mos = None
    try:
        from faster_whisper import WhisperModel
        asr = WhisperModel(os.environ.get("ASR_MODEL", "base.en"), device="cpu", compute_type="int8")
    except Exception as e: print("no speech recognition:", e)
    try:
        import torch, librosa
        mos_model = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True)
        def mos(w):
            y, sr = librosa.load(str(w), sr=16000, mono=True)
            return round(float(mos_model(torch.from_numpy(y).unsqueeze(0), sr)), 2)
    except Exception as e: print("no naturalness estimate:", e)
    mp3 = out / "mp3"; mp3.mkdir(exist_ok=True)
    order = ["now", "natural", "chatterbox", "qwen"]
    for a in ANCHORS:
        for n, e in enumerate(order, 1):
            w = clip(out, a, e)
            if not w.exists(): continue
            row = dict(anchor=a, engine=e, seconds=round(seconds(w), 1), file=f"{a}-{n}-{e}.mp3")
            if asr:
                heard = " ".join(s.text for s in asr.transcribe(str(w), language="en")[0]).strip()
                row.update(heard=heard, word_error=round(word_error(LINES[a], heard), 3))
            if mos: row["naturalness_1_to_5"] = mos(w)
            # Same loudness for every clip so none sounds better only for being louder.
            ff("-i", str(w), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-ac", "1", "-b:a", "128k", str(mp3 / row["file"]))
            rows.append(row); print(row, flush=True)
    (out / "report.json").write_text(json.dumps(rows, indent=1))
    lines = ["GoldCandle anchor voices, before and after (same line, same loudness)", ""]
    for a in ANCHORS:
        lines.append(a.upper())
        for r in (r for r in rows if r["anchor"] == a):
            extra = "".join([f", word errors {r['word_error']:.0%}" if "word_error" in r else "",
                             f", naturalness {r['naturalness_1_to_5']}/5" if "naturalness_1_to_5" in r else ""])
            lines.append(f"  {r['file']}: {r['seconds']} s{extra}")
        lines.append("")
    (out / "report.txt").write_text("\n".join(lines)); print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--engine"); ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    report(a.out) if a.report else run(a.out, a.engine)
