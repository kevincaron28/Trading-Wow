"""Voice options for the four GoldCandle anchors, for Kevin to pick (Dec 22: "make sure all 4 voices are recognizable only
from the voice because podcast is audio only ... designe a couple for each to propose to me, and stay in the wow or goblin
univers"). Three options per goblin, the same line for each option (media/voice_compare.LINES), all free:
  A  today's natural Kokoro voice (the one Kevin picked for the podcast and the Shorts)
  B  a new Kokoro blend: a different base voice, speed and tone, and a small pitch lift or drop that keeps the formants
     (rubberband formant=preserved), so the goblin moves away from the others without the old robotic throat effect
  C  Qwen3-TTS VoiceDesign (Apache-2.0): a voice designed from a written description of the goblin
The four goblins use different base voices in every option, so they stay apart: Grix and Zip American and quick (Grix
mid, Zip high), Mags deep and slow, Fenwick old and British.

Usage: python voice_options.py OUT --engine kokoro|qwen, then python voice_options.py OUT --report (MP3s at the same
loudness, a UTMOS naturalness estimate, and how alike every two goblins sound with Resemblyzer when it is installed).
"""
from __future__ import annotations
import argparse, json, os, pathlib, subprocess as sp, sys, time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from voice_compare import LINES, ff  # noqa: E402

OPTIONS = {
    "grix": [
        dict(id="A", name="Smooth dealer", engine="kokoro", blend=(("am_puck", .7), ("af_bella", .3)), speed=1.06,
             fx="equalizer=f=1250:t=q:w=1.0:g=2"),
        dict(id="B", name="Fast-talking auctioneer", engine="kokoro", blend=(("am_puck", .5), ("am_liam", .3), ("am_eric", .2)),
             speed=1.12, pitch=1.0, fx="equalizer=f=1800:t=q:w=1.2:g=3,equalizer=f=250:t=q:w=1.0:g=-2"),
        dict(id="C", name="Booty Bay showman", engine="qwen",
             instruct="A sly, smug goblin merchant hosting a market show in a busy port town. Adult male, slightly nasal and a "
                      "little raspy, quick and witty, a grin in his voice, warm showman energy, natural conversational rhythm."),
    ],
    "zip": [
        dict(id="A", name="Wired runner", engine="kokoro", blend=(("am_michael", .5), ("am_puck", .2), ("af_sky", .3)), speed=1.14,
             fx="equalizer=f=2500:t=q:w=1.0:g=1.5"),
        dict(id="B", name="Squeaky gearhead", engine="kokoro", blend=(("am_echo", .4), ("af_nova", .3), ("am_puck", .3)),
             speed=1.18, pitch=2.5, fx="equalizer=f=3000:t=q:w=1.0:g=2.5,highpass=f=140"),
        dict(id="C", name="Tinker apprentice", engine="qwen",
             instruct="A young goblin tinker apprentice reporting from a wall of blinking lights. Male, high and bright, a little "
                      "squeaky, fast and breathless, thrilled by everything, natural and human, not cartoonish."),
    ],
    "mags": [
        dict(id="A", name="Raid leader", engine="kokoro", blend=(("am_fenrir", .6), ("am_onyx", .4)), speed=1.0, fx="bass=g=2:f=150"),
        dict(id="B", name="Gruff quartermaster", engine="kokoro", blend=(("am_onyx", .5), ("am_santa", .5)), speed=0.94, pitch=-1.0,
             fx="bass=g=3:f=120,equalizer=f=2200:t=q:w=1.0:g=-1.5"),
        dict(id="C", name="Guild bank keeper", engine="qwen",
             instruct="A calm, stocky goblin raid leader who keeps the guild bank. Adult male, deep and warm with gravel, slow and "
                      "steady, practical and confident, a low chuckle in his voice, natural speech."),
    ],
    "fenwick": [
        dict(id="A", name="Old scholar", engine="kokoro", blend=(("bm_george", .6), ("bm_fable", .4)), speed=0.97,
             fx="vibrato=f=5:d=0.05"),
        dict(id="B", name="Dusty archivist", engine="kokoro", blend=(("bm_lewis", .6), ("bm_daniel", .4)), speed=0.9, pitch=0.5,
             fx="vibrato=f=4.5:d=0.07,equalizer=f=3500:t=q:w=1.0:g=-2"),
        dict(id="C", name="Ancient chronicler", engine="qwen",
             instruct="An ancient goblin chronicler reading letters by candlelight. Elderly British man, dry and gentle, slow and "
                      "measured, creaky and a little breathy, absent-minded but kind, natural speech."),
    ],
}


def wav_of(out, anchor, o): return pathlib.Path(out) / "wav" / f"{anchor}-{o['id']}.wav"


_kk = None
def kokoro(text, wav, o):
    global _kk
    import numpy as np, soundfile as sf
    from voice_compare import phrases
    if _kk is None:
        from kokoro_onnx import Kokoro
        _kk = Kokoro(os.environ["KOKORO_MODEL"], os.environ["KOKORO_VOICES"])
    style = sum(w * _kk.get_voice_style(v) for v, w in o["blend"]); parts, sr = [], 24000
    for ph, pause in phrases(text):
        x, sr = _kk.create(ph, voice=style, speed=o["speed"], lang="en-us"); x = np.asarray(x, np.float32)
        on = np.where(np.abs(x) > 0.01)[0]
        if len(on): x = x[max(0, on[0] - int(.02 * sr)): on[-1] + int(.06 * sr)]
        parts += [x, np.zeros(int(pause * sr), np.float32)]
    dry = wav.with_suffix(".dry.wav"); sf.write(str(dry), np.concatenate(parts[:-1]), sr)
    shift = f"rubberband=pitch={2 ** (o['pitch'] / 12):.4f}:formant=preserved:pitchq=quality," if o.get("pitch") else ""
    ff("-i", str(dry), "-af", f"{shift}{o['fx']},alimiter=limit=0.89:level=disabled", "-ar", "48000", "-ac", "2", str(wav))
    dry.unlink(missing_ok=True)


_qw = None
def qwen(text, wav, o):
    global _qw
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(os.cpu_count() or 4)
    if _qw is None: _qw = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.float32)
    wavs, sr = _qw.generate_voice_design(text=text, language="English", instruct=o["instruct"])
    tmp = wav.with_suffix(".raw.wav"); sf.write(str(tmp), wavs[0], sr)
    ff("-i", str(tmp), "-ar", "48000", "-ac", "2", str(wav)); tmp.unlink(missing_ok=True)


def run(out, engine):
    (pathlib.Path(out) / "wav").mkdir(parents=True, exist_ok=True); log = {}
    for a, opts in OPTIONS.items():
        for o in (o for o in opts if o["engine"] == engine):
            t0 = time.time()
            try:
                (kokoro if engine == "kokoro" else qwen)(LINES[a], wav_of(out, a, o), o)
                log[f"{a}-{o['id']}"] = dict(ok=True, seconds_to_make=round(time.time() - t0, 1))
            except Exception as e:  # one option failing must not hide the others
                log[f"{a}-{o['id']}"] = dict(ok=False, error=f"{type(e).__name__}: {e}"[:300])
            print(a, o["id"], log[f"{a}-{o['id']}"], flush=True)
    (pathlib.Path(out) / f"make-{engine}.json").write_text(json.dumps(log, indent=1))


def report(out):
    out = pathlib.Path(out); mp3 = out / "mp3"; mp3.mkdir(exist_ok=True); rows = []
    mos = enc = None
    try:
        import torch, librosa
        m = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True)
        def mos(w):
            y, _ = librosa.load(str(w), sr=16000, mono=True); return round(float(m(torch.from_numpy(y).unsqueeze(0), 16000)), 2)
    except Exception as e: print("no naturalness estimate:", e)
    try:
        from resemblyzer import VoiceEncoder, preprocess_wav
        ve = VoiceEncoder("cpu"); enc = lambda w: ve.embed_utterance(preprocess_wav(str(w)))
    except Exception as e: print("no voice likeness check:", e)
    embs = {}
    for a, opts in OPTIONS.items():
        for o in opts:
            w = wav_of(out, a, o)
            if not w.exists(): continue
            slug = o["name"].lower().replace(" ", "-").replace("'", ""); f = f"{a}-{o['id']}-{slug}.mp3"
            ff("-i", str(w), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-ac", "1", "-b:a", "128k", str(mp3 / f))
            r = dict(anchor=a, option=o["id"], name=o["name"], engine=o["engine"], file=f)
            if mos: r["naturalness_1_to_5"] = mos(w)
            if enc: embs[(a, o["id"])] = enc(w)
            rows.append(r); print(r, flush=True)
    like = []
    if embs:
        import numpy as np
        for i, (k1, e1) in enumerate(embs.items()):
            for k2, e2 in list(embs.items())[i + 1:]:
                if k1[0] != k2[0]: like.append((round(float(np.dot(e1, e2) / np.linalg.norm(e1) / np.linalg.norm(e2)), 3), k1, k2))
        like.sort(reverse=True)
    (out / "report.json").write_text(json.dumps(dict(options=rows, closest_pairs=[(s, "-".join(a), "-".join(b)) for s, a, b in like[:12]]), indent=1))
    lines = ["GoldCandle voice options (same line per goblin, same loudness)", ""]
    for a in OPTIONS:
        lines.append(a.upper())
        lines += [f"  {r['option']} {r['name']} ({r['engine']}): {r['file']}" + (f", naturalness {r['naturalness_1_to_5']}/5" if "naturalness_1_to_5" in r else "")
                  for r in rows if r["anchor"] == a]
        lines.append("")
    if like: lines += ["Most alike pairs of different goblins (1.0 = same voice):"] + [f"  {s}  {'-'.join(a)} vs {'-'.join(b)}" for s, a, b in like[:8]]
    (out / "report.txt").write_text("\n".join(lines)); print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--engine"); ap.add_argument("--report", action="store_true")
    a = ap.parse_args(); report(a.out) if a.report else run(a.out, a.engine)
