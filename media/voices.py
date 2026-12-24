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

# French (the French weekly, media/french.py; Kevin, Dec 23). Kokoro-82M has one French voice, ff_siwis; each goblin speaks
# French through his own English blend with ff_siwis mixed in (FR_SHARE), read with French phonemes (espeak-ng fr-fr), so he
# keeps his own timbre: measured on the same French line, Grix's blend sits near 150 Hz where ff_siwis alone is about 200 Hz.
# GOLDCANDLE_FRENCH_VOICE=qwen tries Kevin's picked Qwen3-TTS clones (Grix, Mags, Fenwick) speaking French instead; it is
# off until Kevin has heard it. A French line never falls back to an English-only voice (Piper's joe, flite): with no
# French voice the planner stops (show3d.py), so a French show never airs with an English reader.
FR_SHARE = 0.35
FR_LANG = "fr-fr"
# Dec 23 (Kevin: "change the voices and names"): the French host gets a French voice of his own. media/voice_options_fr.py
# designs French voices with Qwen3-TTS VoiceDesign; the one Kevin picks is saved as media/assets/voices/fr/<anchor>.mp3,
# saying FR_REF_LINE, and Qwen3-TTS Base clones it for every French line (media/qwen_voice.py), the same voice every week.
# GOLDCANDLE_FRENCH_VOICE: unset = that picked French voice when its clip is there, else the Kokoro French blend;
# "kokoro" = always the Kokoro French blend; "qwen" = the older try, the anchor's English clone reading French.
FR_REF_LINE = ("Belle semaine sur le parquet, les gobelins. Saphir bleu est en hausse de 81 pour cent cette semaine, "
               "à 12 pièces d'or et 40 d'argent maintenant. Au Cartel Gentepression, on aime les registres bien tenus.")
# What Grix's French voice reads in place of a word it says wrong (only the voice; captions and screens keep the real word).
# Dec 24: the private sample had "hausse" heard as "house" and "Saphir" blurred; media/fr_say_test.py picked the spellings
# a French recogniser heard right most often (run 51488113980, two takes of three show lines each): "ôsse" was heard as
# "hausse" 6 times in 6 (the real spelling 5 in 6, once "House"), "Saphire" as "Saphir" 4 in 4 (the real spelling once
# came out "s'affire"). Whole words only, case kept on the first letter.
SAY_FR = {"hausse": "ôsse", "saphir": "saphire"}
def fr_say(text):
    import re
    for word, said in SAY_FR.items():
        text = re.sub(rf"\b{word}\b", lambda m: said.capitalize() if m.group(0)[0].isupper() else said, text, flags=re.I)
    return text
def french_mode():
    return os.environ.get("GOLDCANDLE_FRENCH_VOICE", "").strip().lower()
def french_ref(anchor):
    """The anchor's picked French voice clip, or None."""
    f = VOICE_DIR / "fr" / f"{anchor}.mp3"
    return f if f.is_file() else None
def french_qwen(anchor="grix"):
    """True when a French line of this anchor is spoken by Qwen: his picked French clip, or the older English-clone try."""
    m = french_mode()
    if m == "kokoro": return False
    return m == "qwen" or french_ref(anchor) is not None

# Lively delivery (media/ROADMAP.md item 19, Dec 21; planned by studio3d/show_delivery.py). A big rise is read a little
# quicker, higher and brighter, a big fall a little slower and lower. Pitch, tone and level only change the sound; the speed
# changes the line's length, which the show planner measures from the real clip. The show's loudness is still set to -14
# LUFS at the end (broadcast_v2's encoder), so the extra level only lifts the line against its neighbours.
MOODS = {"up": dict(speed=1.05, pitch=_st(0.8), fx="equalizer=f=3000:t=q:w=1.2:g=2.5,volume=1.5dB"),
         "down": dict(speed=0.96, pitch=_st(-0.6), fx="equalizer=f=220:t=q:w=1.0:g=1.5")}
# Seconds of pause before the figure (the measured gap is stretched to this, never shortened). Inside it, all but EDGE
# seconds at each end is made true silence, so Rhubarb sees a pause long enough to close the mouth (it bridges pauses
# under about 0.35 s with a half-open mouth, and hears the voice's quiet breath as speech).
PAUSE = 0.45
EDGE = 0.03
SOUND_GAP = 0.12    # seconds between a goblin sound and the line it opens

def _ffmpeg(args):
    sp.run(["ffmpeg", "-y", "-v", "error", *args], check=True, timeout=120)

# Dec 22 v3 (Kevin: "refine voices ... less robot", then picked "Podcast and Shorts"): no pitch or formant shift. The
# rubberband shift with shifted formants was the robotic edge; on the same lines a UTMOS naturalness estimate rose from
# 3.1-3.7 to 4.0-4.5 for all four anchors without it (media/voice_compare.py). Each goblin keeps his own Kokoro blend,
# speed, tone EQ and mood (a mood still changes the speed, tone and level). GOLDCANDLE_VOICE=classic brings the shift back.
def natural():
    return os.environ.get("GOLDCANDLE_VOICE", "natural") != "classic"

def effect_chain(anchor, rate, mood=None):
    p = PROFILES[anchor]; m = MOODS.get(mood, {})
    if natural():
        return [f"{p['fx']}{',' + m['fx'] if m.get('fx') else ''},alimiter=limit=0.89:level=disabled,afade=t=in:st=0:d=0.05"]
    pitch = p["pitch"] * m.get("pitch", 1.0)
    # rubberband changes pitch without changing length; formant=shifted gives the small goblin throat.
    shift = f"rubberband=pitch={pitch:.4f}:formant=shifted:pitchq=quality"
    # Fallback for an ffmpeg without librubberband: resample (shifts pitch and formants) then restore the length.
    fallback = f"asetrate={rate}*{pitch:.4f},aresample={rate},atempo={1 / pitch:.4f}"
    # The short fade-in removes the filters' start-up click; the limiter keeps peaks under full scale.
    tail = f"{p['fx']}{',' + m['fx'] if m.get('fx') else ''},alimiter=limit=0.89:level=disabled,afade=t=in:st=0:d=0.05"
    return [f"{shift},{tail}", f"{fallback},{tail}"]

def _level(wav):
    """RMS level of a clip, or None if it can't be read (no numpy, no ffmpeg)."""
    try:
        import numpy as np
        x = np.frombuffer(sp.check_output(["ffmpeg", "-v", "error", "-i", str(wav), "-f", "f32le", "-ac", "1", "-"]), np.float32)
        return float(np.sqrt(np.mean(np.nan_to_num(x) ** 2))) if len(x) else 0.0
    except (OSError, sp.SubprocessError, ImportError):
        return None

def apply_effects(dry, wav, anchor, rate=None, mood=None, plain=False):
    """Write `wav` = `dry` with the anchor's effects. Returns True, or False after copying the dry voice.
    Every result is checked: a filter chain that goes silent or blows up into noise is never used.
    (Seen in ffmpeg 7: vibrato straight after rubberband feeding biquad filters can turn the clip into noise.)"""
    rate = rate or _rate(dry)
    base = _level(dry)
    for chain in (effect_chain(anchor, rate, mood) if not plain else
                  [f"{MOODS.get(mood, {}).get('fx', 'anull')},alimiter=limit=0.89:level=disabled,afade=t=in:st=0:d=0.05"]):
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
def fr_blend(anchor):
    """(voice id, weight) pairs of an anchor's French voice: his own blend, with ff_siwis mixed in."""
    return tuple((v, w * (1 - FR_SHARE)) for v, w in PROFILES[anchor]["kokoro"]) + (("ff_siwis", FR_SHARE),)

def fr_phonemes(text, vocab):
    """French phonemes for Kokoro, with espeak's language-switch marks removed: on "GoldCandle" espeak switches to English
    and writes "(en)...(fr)", whose letters would otherwise be spoken."""
    import phonemizer
    ph = phonemizer.phonemize(text, FR_LANG, preserve_punctuation=True, with_stress=True, language_switch="remove-flags")
    return "".join(c for c in ph if c in vocab).strip()

def kokoro_say(text, wav, anchor, speed=1.0, lang="en"):
    global _kokoro
    import soundfile as sf
    from kokoro_onnx import Kokoro
    if _kokoro is None: _kokoro = Kokoro(os.environ["KOKORO_MODEL"], os.environ["KOKORO_VOICES"])
    p = PROFILES[anchor]
    if lang == "fr":
        style = sum(w * _kokoro.get_voice_style(v) for v, w in fr_blend(anchor))
        samples, sr = _kokoro.create(fr_phonemes(text, _kokoro.tokenizer.vocab), voice=style, speed=p["speed"] * speed,
                                     lang=FR_LANG, is_phonemes=True)
    else:
        style = sum(w * _kokoro.get_voice_style(v) for v, w in p["kokoro"])
        samples, sr = _kokoro.create(text, voice=style, speed=p["speed"] * speed, lang="en-us")
    sf.write(str(wav), samples, sr)

def piper_say(txt, wav, anchor, speed=1.0):
    import importlib.util
    mod = "piper_tts" if importlib.util.find_spec("piper_tts") else "piper"
    sp.run([sys.executable, "-m", mod, "-m", os.environ["PIPER_VOICE"], "-f", str(wav), "-i", str(txt),
            "--length-scale", f"{PROFILES[anchor]['piper_scale'] / speed:.3f}", "--sentence-silence", "0.15"], check=True, timeout=90)

# Dec 22 v4, Kevin's picks after hearing three options each (voice_options.py): "garix voic c, zip a, mags c, fenwick c".
# Grix, Mags and Fenwick speak in the voices Qwen3-TTS VoiceDesign (Apache-2.0) made from a description of each goblin,
# locked to the sample Kevin heard: Qwen3-TTS 1.7B Base clones media/assets/voices/<anchor>.mp3 with its own words, so the
# voice is the same every line and every week. Zip keeps his natural Kokoro voice (option A). Without the Qwen engine
# (QWEN_PYTHON unset, or any failure) a line falls back to that anchor's Kokoro voice, so an episode never fails on a voice.
QWEN_ANCHORS = ("grix", "mags", "fenwick")
QWEN_MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-Base"
VOICE_DIR = pathlib.Path(__file__).resolve().parent / "assets" / "voices"
# What each reference clip says (the line it was designed on: media/voice_compare.LINES).
REF_TEXT = {
    "grix": "Heh. Welcome back to GoldCandle Weekly, traders. Big week on the floor. Black Lotus jumped forty percent, "
            "and the GoldCandle one hundred closed the week up six percent.",
    "mags": "Alright, raiders, listen up. Flask of the Titans fell twelve percent this week, so the guild bank "
            "goes a little further before raid night.",
    "fenwick": "Ah, a letter from Blizzard. In my day, we read these by candlelight. This week brings a set of "
               "hotfixes, and the mage changes are now live.",
}

def qwen_available(anchor, lang="en"):
    py = os.environ.get("QWEN_PYTHON")
    if lang == "fr" and not french_qwen(anchor): return False
    return anchor in QWEN_ANCHORS and bool(py) and pathlib.Path(py).is_file() and (VOICE_DIR / f"{anchor}.mp3").is_file()

_worker, _worker_failed = None, False
def _answer(w):
    """The worker's next JSON answer; lines that aren't JSON are skipped."""
    import json
    while True:
        line = w.stdout.readline()
        if not line: return None
        try: return json.loads(line)
        except ValueError: continue

def stop_qwen():
    """End the worker now and free its model's memory (also run at exit)."""
    global _worker
    w, _worker = _worker, None
    if w is None or w.poll() is not None: return
    try:
        w.stdin.close(); w.wait(timeout=10)
    except Exception:  # noqa: BLE001
        w.kill()

def qwen_say(text, wav, anchor, lang="en", take=0):
    """take: 0 as always; 1, 2 ... another reading of the same line (another seed). One line through the Qwen worker (media/qwen_voice.py in its own environment, started once and kept open). If the
    worker can't start, it isn't tried again in this run: one model in memory, never two."""
    import json
    global _worker, _worker_failed
    if _worker_failed: raise RuntimeError("Qwen worker unavailable in this run")
    if _worker is None or _worker.poll() is not None:
        if _worker is not None: _worker_failed = True; raise RuntimeError("Qwen worker stopped")
        _worker = sp.Popen([os.environ["QWEN_PYTHON"], str(pathlib.Path(__file__).with_name("qwen_voice.py"))],
                           stdin=sp.PIPE, stdout=sp.PIPE, text=True, bufsize=1)
        import atexit; atexit.register(stop_qwen)
        if not (_answer(_worker) or {}).get("ready"):
            _worker.kill(); _worker_failed = True; raise RuntimeError("Qwen worker did not start")
    if lang == "fr": text = fr_say(text)
    _worker.stdin.write(json.dumps({"text": text, "out": str(wav), "anchor": anchor,
                                    "language": "French" if lang == "fr" else "English",
                                    **({"take": take} if take else {})}) + "\n"); _worker.stdin.flush()
    ans = _answer(_worker) or {"ok": False, "error": "worker stopped"}
    if not ans.get("ok"): raise RuntimeError(ans.get("error"))
    # A sampled voice can now and then run on or cut short: a line far from a normal speaking rate falls back to Kokoro.
    n = max(1, len(str(text).split())); secs = float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                                                       "-of", "csv=p=0", str(wav)]))
    if not 0.15 * n <= secs <= 0.75 * n + 2.0: raise RuntimeError(f"{secs:.1f} s for {n} words")

def say(txt, wav, anchor, lang="en"):
    """Speak the text file `txt` into `wav` as `anchor`. Returns the engine used, or None if no neural engine ran.
    lang "fr": French (Kokoro's French blend, or Qwen with GOLDCANDLE_FRENCH_VOICE=qwen); never Piper's English voice."""
    anchor = anchor if anchor in PROFILES else "grix"
    txt, wav = pathlib.Path(txt), pathlib.Path(wav)
    dry = wav.with_name(wav.stem + ".dry.wav")
    engine = None
    if qwen_available(anchor, lang):
        try:
            qwen_say(txt.read_text(encoding="utf-8"), dry, anchor, lang); engine = "qwen"
        except Exception as e:  # missing package or model: the anchor's Kokoro voice
            print(f"Qwen voice unavailable ({type(e).__name__}: {e}); using Kokoro", flush=True)
    if engine is None and kokoro_available():
        try:
            kokoro_say(txt.read_text(encoding="utf-8"), dry, anchor, lang=lang); engine = "kokoro"
        except Exception as e:  # missing package, model or voice: fall through to Piper
            print(f"Kokoro unavailable ({type(e).__name__}); trying Piper", flush=True)
    if engine is None and os.environ.get("PIPER_VOICE") and lang != "fr":
        try:
            piper_say(txt, dry, anchor); engine = "piper"
        except (OSError, sp.SubprocessError, ValueError):
            print("Neural voice unavailable; using offline fallback", flush=True)
    if engine is None: return None
    apply_effects(dry, wav, anchor, plain=engine == "qwen")
    if not os.environ.get("GOLDCANDLE_KEEP_DRY"): dry.unlink(missing_ok=True)
    return f"{engine}:{anchor}" + (":fr" if lang == "fr" else "")


# ---------------------------------------------------------------- lively delivery (ROADMAP item 19)
OUT_SR = 48000

def _dry(text, dry, anchor, speed, lang="en"):
    """Speak `text` into `dry` with the best engine there is. Returns "qwen", "kokoro", "piper" or None.
    (A Qwen voice has no speed control; a mood still changes its tone and level.) French never uses Piper's English voice."""
    if qwen_available(anchor, lang):
        try:
            qwen_say(text, dry, anchor, lang); return "qwen"
        except Exception as e:
            print(f"Qwen voice unavailable ({type(e).__name__}: {e}); using Kokoro", flush=True)
    if kokoro_available():
        try:
            kokoro_say(text, dry, anchor, speed, lang); return "kokoro"
        except Exception as e:
            print(f"Kokoro unavailable ({type(e).__name__}); trying Piper", flush=True)
    if os.environ.get("PIPER_VOICE") and lang != "fr":
        txt = dry.with_suffix(".in.txt"); txt.write_text(text, encoding="utf-8")
        try:
            piper_say(txt, dry, anchor, speed); return "piper"
        except (OSError, sp.SubprocessError, ValueError):
            return None
        finally:
            txt.unlink(missing_ok=True)
    return None

def _read(wav):
    import numpy as np
    raw = sp.check_output(["ffmpeg", "-v", "error", "-i", str(wav), "-f", "f32le", "-ac", "1", "-ar", str(OUT_SR), "-"])
    return np.frombuffer(raw, np.float32).copy()

def _write(wav, x):
    """48 kHz stereo 16-bit, like apply_effects writes."""
    import numpy as np, wave
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2"); st = np.repeat(pcm[:, None], 2, axis=1)
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(OUT_SR); w.writeframes(st.tobytes())

def _frames(x, hop):
    import numpy as np
    n = len(x) // hop
    return np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1)) if n else np.zeros(0)

def span(x):
    """(start, end) of audible speech in seconds: the same test as broadcast_v2.speech_span (20 ms frames)."""
    import numpy as np
    hop = OUT_SR // 50; r = _frames(x, hop)
    if not len(r): return 0.0, len(x) / OUT_SR
    on = np.where(r > max(0.01, r.max() * 0.06))[0]
    if not len(on): return 0.0, len(x) / OUT_SR
    return on[0] * hop / OUT_SR, (on[-1] + 1) * hop / OUT_SR

def gaps(x, lo, hi, least=0.04):
    """Quiet stretches (start, end) of at least `least` seconds between lo and hi (10 ms frames)."""
    import numpy as np
    hop = OUT_SR // 100; r = _frames(x, hop)
    if not len(r): return []
    thr = max(0.01, r.max() * 0.06); out, run = [], None
    for i in range(int(lo * 100), min(len(r), int(hi * 100))):
        if r[i] <= thr:
            run = i if run is None else run
        else:
            if run is not None and (i - run) / 100 >= least: out.append((run / 100, i / 100))
            run = None
    return out

def _weights(words):
    """Share of the line's time each word takes (broadcast_v2.word_times' rule: letters plus 2, more after punctuation)."""
    import re
    return [len(re.sub(r"\W", "", w)) + 2 + (3 if w[-1] in ",;:—" else 5 if w[-1] in ".!?" else 0) for w in words]

def perform(text, wav, anchor, delivery, lang="en"):
    """Speak one show line with its delivery (studio3d/show_delivery.py: mood, pause_at, sound) into `wav`.
    Returns {"engine", "said", "words": (start, end), "pause": (start, end) or None, "pause_at", "sound": (start, end) or
    None}, all in seconds within the clip; or None when no neural voice ran (the caller then speaks it the old way).
    Any problem with a touch drops that touch, never the line."""
    import numpy as np
    anchor = anchor if anchor in PROFILES else "grix"
    wav = pathlib.Path(wav); d = delivery or {}; mood = d.get("mood") if d.get("mood") in MOODS else None
    words = str(text).split(); at = d.get("pause_at")
    at = at if isinstance(at, int) and 0 < at < len(words) else None
    spoken = list(words)
    if at and spoken[at - 1][-1] not in ",;:.!?—": spoken[at - 1] += " —"     # Kokoro takes a breath at a dash
    dry = wav.with_name(wav.stem + ".dry.wav"); wet = wav.with_name(wav.stem + ".wet.wav")
    fr = {"lang": lang} if lang != "en" else {}   # an English line calls _dry exactly as before
    engine = _dry(" ".join(spoken), dry, anchor, MOODS.get(mood, {}).get("speed", 1.0), **fr)
    if engine is None: return None
    try:
        apply_effects(dry, wet, anchor, mood=mood, plain=engine == "qwen"); x = _read(wet)
    except (OSError, sp.SubprocessError, ValueError):
        return None
    finally:
        dry.unlink(missing_ok=True); wet.unlink(missing_ok=True)
    a, e = span(x); pause = None
    if at:
        # Where the figure should start if time were spread by word length, then the longest quiet stretch near it: the
        # voice breathes at the dash it was given there, which is longer than the small gaps between words.
        wts = _weights(spoken); guess = a + (e - a) * sum(wts[:at]) / sum(wts)
        near = [g for g in gaps(x, a + 0.05, e - 0.05) if abs((g[0] + g[1]) / 2 - guess) <= 0.45]
        if near:
            g0, g1 = max(near, key=lambda g: (round(g[1] - g[0], 2), -abs((g[0] + g[1]) / 2 - guess)))
            add = max(0.0, PAUSE - (g1 - g0)); mid = int((g0 + g1) / 2 * OUT_SR)
            q0, q1 = int((g0 + EDGE) * OUT_SR), int((g1 - EDGE) * OUT_SR)
            if q1 > q0:   # the quiet stretch becomes true silence, with 5 ms fades so nothing clicks
                f = min(int(0.005 * OUT_SR), (q1 - q0) // 2)
                if f: x[q0:q0 + f] *= np.linspace(1, 0, f, dtype=np.float32); x[q1 - f:q1] *= np.linspace(0, 1, f, dtype=np.float32)
                x[q0 + f:q1 - f] = 0.0
            x = np.concatenate([x[:mid], np.zeros(int(add * OUT_SR), np.float32), x[mid:]])
            pause = (g0, g1 + add); e += add
    said, sound = " ".join(words), None
    if d.get("sound"):
        try:
            sdry = wav.with_name(wav.stem + ".sound.dry.wav"); swet = wav.with_name(wav.stem + ".sound.wet.wav")
            se = _dry(d["sound"], sdry, anchor, 1.0, **fr)
            if se:
                apply_effects(sdry, swet, anchor, plain=se == "qwen"); y = _read(swet); s0, s1 = span(y)
                y = y[max(0, int((s0 - 0.02) * OUT_SR)): int((s1 + 0.03) * OUT_SR)]
                y[: int(0.01 * OUT_SR)] *= np.linspace(0, 1, int(0.01 * OUT_SR), dtype=np.float32)
                head = np.concatenate([y, np.zeros(int(SOUND_GAP * OUT_SR), np.float32)])
                cut = max(0, int((a - 0.02) * OUT_SR)); x = np.concatenate([head, x[cut:]])
                shift = len(head) / OUT_SR - cut / OUT_SR
                sound = (0.02, 0.02 + (s1 - s0)); a, e = a + shift, e + shift
                pause = (pause[0] + shift, pause[1] + shift) if pause else None
                said = d["sound"] + " " + said
        except (OSError, sp.SubprocessError, ValueError) as ex:
            print(f"Goblin sound skipped for {anchor} ({type(ex).__name__})", flush=True)
        finally:
            for f in (wav.with_name(wav.stem + ".sound.dry.wav"), wav.with_name(wav.stem + ".sound.wet.wav")): f.unlink(missing_ok=True)
    _write(wav, x)
    return {"engine": f"{engine}:{anchor}" + (":fr" if lang == "fr" else ""), "said": said, "words": (round(a, 3), round(e, 3)),
            "pause": (round(pause[0], 3), round(pause[1], 3)) if pause else None, "pause_at": at if pause else None,
            "sound": sound, "mood": mood}
