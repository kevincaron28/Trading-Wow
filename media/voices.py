"""GoldCandle anchor voices: one goblin voice per desk, free and offline.

Each anchor = a base text-to-speech voice + a short ffmpeg effect chain that keeps the timing (pitch and tone
only, never tempo), so captions, word timings and Rhubarb lip sync line up exactly as before.

Engines, best first (all free, run on the GitHub runner, no API keys):
  kokoro  Kokoro-82M (Apache-2.0) through kokoro-onnx (MIT). Model files come from the kokoro-onnx GitHub release
          (model-files-v1.0). Set KOKORO_MODEL and KOKORO_VOICES to the two files to switch it on.
  piper   PIPER_VOICE (the licence-checked en_US-joe-medium, CC0) for every anchor, with that anchor's effects.
  flite   ffmpeg's built-in voice, last resort, no effects.
Any failure in an effect falls back to the dry voice, so an episode never fails because of a voice effect.
"""
import os, subprocess as sp, sys, pathlib, shutil

# Which anchor presents which kind of episode (news_team.py's desk, with "news" for main's Blizzard news kind).
DESK = {"daily": "grix", "weekly": "grix", "alert": "zip", "raid": "mags", "news": "fenwick",
        "patch": "fenwick", "bluepost": "fenwick"}
def anchor_for(kind): return DESK.get(kind, "grix")

# Closing line, spoken after the last story. Short, in the anchor's own voice, always "Search GoldCandle".
SIGN_OFF = {
    "grix": "Grix out. Search GoldCandle, free on Google Play.",
    "zip": "Zip out! Want alerts like this? Search GoldCandle on Google Play.",
    "mags": "Good luck tonight, raiders. Search GoldCandle on Google Play.",
    "fenwick": "That's the fine print. Search GoldCandle on Google Play.",
}

def _st(semitones): return 2 ** (semitones / 12)
# kokoro: base voice and speed (Kokoro voice ids, US 'am_' / British 'bm_' male voices).
# piper_scale: Piper length scale when Kokoro is not available (lower = faster).
# pitch: rubberband pitch ratio with shifted formants (smaller, cartoon throat); fx: the anchor's tone.
PROFILES = {
    # Grix GoldCandle: the sly merchant host. Raised, nasal, quick.
    "grix": dict(kokoro="am_puck", speed=1.15, piper_scale=0.88, pitch=_st(3.0),
                 fx="highpass=f=110,equalizer=f=1300:t=q:w=1.2:g=5,equalizer=f=3200:t=q:w=1.5:g=2,treble=g=2"),
    # Zip GoldCandle: the young, wired alert runner. Highest and fastest, bright.
    "zip": dict(kokoro="am_michael", speed=1.25, piper_scale=0.8, pitch=_st(5.0),
                fx="highpass=f=170,equalizer=f=1800:t=q:w=1.4:g=4,treble=g=4"),
    # Mags GoldCandle: the calm, stocky raid leader. Lowest goblin, warm chest and a little grit.
    "mags": dict(kokoro="am_fenrir", speed=1.1, piper_scale=0.95, pitch=_st(1.5),
                 fx="bass=g=4:f=140,equalizer=f=900:t=q:w=1.2:g=3,asoftclip=type=atan:param=1.3,volume=0.9"),
    # Fenwick GoldCandle: the ancient patch-notes reader. Slower, thin, a slight tremble, old-radio tone.
    "fenwick": dict(kokoro="bm_george", speed=1.0, piper_scale=1.05, pitch=_st(2.0),
                    fx="highpass=f=190,lowpass=f=6000,equalizer=f=1500:t=q:w=1.0:g=4,vibrato=f=5.2:d=0.12"),
}

def _ffmpeg(args):
    sp.run(["ffmpeg", "-y", "-v", "error", *args], check=True, timeout=120)

def effect_chain(anchor, rate):
    p = PROFILES[anchor]
    # rubberband changes pitch without changing length; formant=shifted gives the small goblin throat.
    shift = f"rubberband=pitch={p['pitch']:.4f}:formant=shifted:pitchq=quality"
    # Fallback for an ffmpeg without librubberband: resample (shifts pitch and formants) then restore the length.
    fallback = f"asetrate={rate}*{p['pitch']:.4f},aresample={rate},atempo={1 / p['pitch']:.4f}"
    # The short fade-in removes the filters' start-up click; the limiter keeps peaks under full scale.
    tail = f"{p['fx']},alimiter=limit=0.89:level=disabled,afade=t=in:st=0:d=0.05"
    return [f"{shift},{tail}", f"{fallback},{tail}"]

def _level(wav):
    """RMS level of a clip, or None if it can't be read (no numpy, no ffmpeg)."""
    try:
        import numpy as np
        x = np.frombuffer(sp.check_output(["ffmpeg", "-v", "error", "-i", str(wav), "-f", "f32le", "-ac", "1", "-"]), np.float32)
        return float(np.sqrt(np.mean(np.nan_to_num(x) ** 2))) if len(x) else 0.0
    except (OSError, sp.SubprocessError, ImportError):
        return None

def apply_effects(dry, wav, anchor, rate=None):
    """Write `wav` = `dry` with the anchor's effects. Returns True, or False after copying the dry voice.
    Every result is checked: a filter chain that goes silent or blows up into noise is never used.
    (Seen in ffmpeg 7: vibrato straight after rubberband feeding biquad filters can turn the clip into noise.)"""
    rate = rate or _rate(dry)
    base = _level(dry)
    for chain in effect_chain(anchor, rate):
        try:
            _ffmpeg(["-i", str(dry), "-af", chain, "-ar", "48000", "-ac", "2", str(wav)])
        except (OSError, sp.SubprocessError):
            continue
        level = _level(wav)
        if base is None or level is None or 0.25 * base < level < 3 * base: return True
        print(f"Voice effect for {anchor} sounded wrong (level {level:.3f} vs {base:.3f}); trying the next one", flush=True)
    print(f"Voice effects unavailable for {anchor}; using the dry voice", flush=True)
    _ffmpeg(["-i", str(dry), "-ar", "48000", "-ac", "2", str(wav)])
    return False

def _rate(wav):
    try:
        out = sp.check_output(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                               "-of", "csv=p=0", str(wav)], text=True).strip()
        return int(out)
    except (OSError, sp.SubprocessError, ValueError):
        return 24000

_kokoro = None
def kokoro_available():
    m, v = os.environ.get("KOKORO_MODEL"), os.environ.get("KOKORO_VOICES")
    return bool(m and v and pathlib.Path(m).is_file() and pathlib.Path(v).is_file())
def kokoro_say(text, wav, anchor):
    global _kokoro
    import soundfile as sf
    from kokoro_onnx import Kokoro
    if _kokoro is None: _kokoro = Kokoro(os.environ["KOKORO_MODEL"], os.environ["KOKORO_VOICES"])
    p = PROFILES[anchor]
    samples, sr = _kokoro.create(text, voice=p["kokoro"], speed=p["speed"], lang="en-us")
    sf.write(str(wav), samples, sr)

def piper_say(txt, wav, anchor):
    import importlib.util
    mod = "piper_tts" if importlib.util.find_spec("piper_tts") else "piper"
    sp.run([sys.executable, "-m", mod, "-m", os.environ["PIPER_VOICE"], "-f", str(wav), "-i", str(txt),
            "--length-scale", str(PROFILES[anchor]["piper_scale"]), "--sentence-silence", "0.15"], check=True, timeout=90)

def say(txt, wav, anchor):
    """Speak the text file `txt` into `wav` as `anchor`. Returns the engine used, or None if no neural engine ran."""
    anchor = anchor if anchor in PROFILES else "grix"
    txt, wav = pathlib.Path(txt), pathlib.Path(wav)
    dry = wav.with_name(wav.stem + ".dry.wav")
    engine = None
    if kokoro_available():
        try:
            kokoro_say(txt.read_text(encoding="utf-8"), dry, anchor); engine = "kokoro"
        except Exception as e:  # missing package, model or voice: fall through to Piper
            print(f"Kokoro unavailable ({type(e).__name__}); trying Piper", flush=True)
    if engine is None and os.environ.get("PIPER_VOICE"):
        try:
            piper_say(txt, dry, anchor); engine = "piper"
        except (OSError, sp.SubprocessError, ValueError):
            print("Neural voice unavailable; using offline fallback", flush=True)
    if engine is None: return None
    apply_effects(dry, wav, anchor)
    if not os.environ.get("GOLDCANDLE_KEEP_DRY"): dry.unlink(missing_ok=True)
    return f"{engine}:{anchor}"
