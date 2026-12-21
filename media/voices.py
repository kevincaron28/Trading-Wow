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
DESK = {"daily": "grix", "weekly": "grix", "alert": "zip", "raid": "mags", "news": "fenwick", "gap": "zip",
        "patch": "fenwick", "bluepost": "fenwick"}
def anchor_for(kind): return DESK.get(kind, "grix")

# Closing line, spoken after the last story, in the anchor's own voice: about 2 s, always "subscribe" and "WoW Forever deals"
# (Kevin, Dec 21, ROADMAP item 36: the app plug moved to the video description). The live show uses show_script.CLOSE.
SIGN_OFF = {
    "grix": "Heh. Subscribe for daily WoW Forever deals.",
    "zip": "Zip out! Subscribe for WoW Forever deals.",
    "mags": "Raiders, subscribe for daily WoW Forever deals.",
    "fenwick": "Subscribe for daily WoW Forever deals, friends.",
}

def _st(semitones): return 2 ** (semitones / 12)
# Dec 18 v2 (Kevin: "love the voices, they just seem a bit radio or AI generated"): the character now comes mostly
# from blending Kokoro voices (a natural voice, no filter artifacts), a near-natural speaking speed and only a small
# pitch lift; the strong EQ, band limiting and saturation that made v1 sound like a radio are gone.
# kokoro: (voice id, weight) pairs blended into one voice; speed: Kokoro speaking speed (1.0 = natural).
# piper_scale: Piper length scale when Kokoro is not available (lower = faster).
# pitch: rubberband pitch ratio with shifted formants (a slightly smaller throat); fx: a light touch of tone.
PROFILES = {
    # Grix GoldCandle: the sly merchant host. Brighter blend, lifted a little, quick but relaxed.
    "grix": dict(kokoro=(("am_puck", 0.7), ("af_bella", 0.3)), speed=1.06, piper_scale=0.9, pitch=_st(1.5),
                 fx="equalizer=f=1250:t=q:w=1.0:g=2"),
    # Zip GoldCandle: the young, wired alert runner. Lightest blend, highest and fastest.
    "zip": dict(kokoro=(("am_michael", 0.5), ("am_puck", 0.2), ("af_sky", 0.3)), speed=1.14, piper_scale=0.82, pitch=_st(3.0),
                fx="equalizer=f=2500:t=q:w=1.0:g=1.5"),
    # Mags GoldCandle: the calm, stocky raid leader. Deepest blend, unhurried, a touch of chest warmth.
    "mags": dict(kokoro=(("am_fenrir", 0.6), ("am_onyx", 0.4)), speed=1.0, piper_scale=0.97, pitch=_st(1.0),
                 fx="bass=g=2:f=150"),
    # Fenwick GoldCandle: the ancient patch-notes reader. Older British blend, slower, the faintest tremble.
    "fenwick": dict(kokoro=(("bm_george", 0.6), ("bm_fable", 0.4)), speed=0.97, piper_scale=1.05, pitch=_st(1.5),
                    fx="vibrato=f=5:d=0.05"),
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
    style = sum(w * _kokoro.get_voice_style(v) for v, w in p["kokoro"])
    samples, sr = _kokoro.create(text, voice=style, speed=p["speed"], lang="en-us")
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
