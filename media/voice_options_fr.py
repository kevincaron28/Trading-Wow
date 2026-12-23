"""French voice options for the host of Semaine en Or, the French weekly (media/french.py), for Kevin to pick (Dec 23: "we
continue working on french weekly tomorrow, change the voices and names", then Dec 23 "lets start tommroows work for the
french show"). Same idea as media/voice_options.py for the English cast: every option says the same French line, at the
same loudness, all free and offline:

  A  today's French voice: Grix's own Kokoro blend with Kokoro's one French voice (ff_siwis) mixed in (voices.fr_blend)
  B-D  Qwen3-TTS VoiceDesign (Apache-2.0, French is one of its ten languages): a new voice designed from a written
       description of a goblin host speaking French. B and D ask for a Quebec accent, C for standard European French.

Whatever Kevin picks becomes the host's locked French voice the way the English picks did: the option's clip is saved as
media/assets/voices/fr/<anchor>.mp3 with the line it says (voices.REF_TEXT_FR), and Qwen3-TTS Base clones it for every
French line (media/qwen_voice.py), so the voice is the same every week.

The report gives, per option: how well a French speech recogniser (faster-whisper "small", French) hears the line back
(word errors; a low number means the words come out clearly), the UTMOS naturalness estimate (trained on English speech,
so only a rough guide for French) and the speaking rate. Nothing here posts anywhere.

Usage: python voice_options_fr.py OUT --engine kokoro|qwen, then python voice_options_fr.py OUT --report.
"""
from __future__ import annotations
import argparse, json, os, pathlib, re, subprocess as sp, sys, time, unicodedata

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# The line every option says: a hello with no name in it (the name is Kevin's pick too), a real story line from the
# Dec 22 weekly (recap/113/weekly-2026-12-22.json, the same words media/french.py wrote) and a goblin line from the
# French bank (studio3d/show_fr.QUIP). About 14 s.
LINE = ("Belle semaine sur le parquet, les gobelins. Saphir bleu est en hausse de 81 pour cent cette semaine, "
        "à 12 pièces d'or et 40 d'argent maintenant. Au Cartel Gentepression, on aime les registres bien tenus.")

OPTIONS = [
    dict(id="A", name="Grix en français (aujourd'hui)", engine="kokoro", anchor="grix", accent="France (Kokoro)",
         note="Today's voice: Grix's English blend with Kokoro's one French voice mixed in."),
    dict(id="B", name="Bonimenteur de Baie-du-Butin", engine="qwen", accent="Québec", seed=11,
         instruct="A sly goblin merchant hosting a weekly market show, speaking French with a natural Québécois accent from "
                  "Montréal. Adult male, mid-pitched, slightly nasal and a little raspy, quick and witty, a grin in his "
                  "voice, warm showman energy, natural conversational rhythm, not cartoonish."),
    dict(id="C", name="Animateur radio de Gadgetzan", engine="qwen", accent="France", seed=23,
         instruct="A smooth goblin radio host presenting a market recap, speaking standard European French with a Paris "
                  "accent. Adult male, mid-pitched, bright and clear, playful and confident, a smile in his voice, "
                  "natural broadcast rhythm, not cartoonish."),
    dict(id="D", name="Vieux crieur d'encan", engine="qwen", accent="Québec", seed=37,
         instruct="A gravelly old goblin auctioneer from the countryside, speaking French with a strong, warm Québécois "
                  "accent. Adult male, deeper and husky, lively and folksy, a low chuckle in his voice, unhurried but "
                  "energetic, natural speech."),
]
ASR_MODEL = "small"


def ff(*args):
    sp.run(["ffmpeg", "-y", "-v", "error", *args], check=True, timeout=300)


def wav_of(out, o): return pathlib.Path(out) / "wav" / f"host-{o['id']}.wav"


def slug(o):
    s = unicodedata.normalize("NFKD", o["name"]).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


_kk = None
def kokoro(text, wav, o):
    """Today's French voice, exactly as the show speaks it (voices.kokoro_say with lang fr, then the anchor's light tone)."""
    import voices
    dry = wav.with_suffix(".dry.wav")
    voices.kokoro_say(text, dry, o["anchor"], lang="fr")
    voices.apply_effects(dry, wav, o["anchor"]); dry.unlink(missing_ok=True)


_qw = None
def qwen(text, wav, o):
    global _qw
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(os.cpu_count() or 4)
    if _qw is None: _qw = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.float32)
    torch.manual_seed(o.get("seed", 0))
    wavs, sr = _qw.generate_voice_design(text=text, language="French", instruct=o["instruct"])
    tmp = wav.with_suffix(".raw.wav"); sf.write(str(tmp), wavs[0], sr)
    ff("-i", str(tmp), "-ar", "48000", "-ac", "2", str(wav)); tmp.unlink(missing_ok=True)


def run(out, engine):
    (pathlib.Path(out) / "wav").mkdir(parents=True, exist_ok=True); log = {}
    for o in (o for o in OPTIONS if o["engine"] == engine):
        t0 = time.time()
        try:
            (kokoro if engine == "kokoro" else qwen)(LINE, wav_of(out, o), o)
            log[o["id"]] = dict(ok=True, seconds_to_make=round(time.time() - t0, 1))
        except Exception as e:  # one option failing must not hide the others
            log[o["id"]] = dict(ok=False, error=f"{type(e).__name__}: {e}"[:300])
        print(o["id"], log[o["id"]], flush=True)
    (pathlib.Path(out) / f"make-{engine}.json").write_text(json.dumps(log, indent=1))


# ---------------------------------------------------------------- the report
def words(t):
    """Lower-case French words, accents folded, apostrophes split (l'or -> l or), digits kept."""
    t = unicodedata.normalize("NFKD", str(t).lower()).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9]+", t.replace("pourcent", "pour cent").replace("%", " pour cent"))


def word_error(ref, hyp):
    r, h = words(ref), words(hyp)
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
    return d[len(h)] / max(1, len(r))


def seconds(w):
    return float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(w)]))


def report(out):
    out = pathlib.Path(out); mp3 = out / "mp3"; mp3.mkdir(exist_ok=True); rows = []
    asr = mos = None
    try:
        from faster_whisper import WhisperModel
        asr = WhisperModel(os.environ.get("ASR_MODEL", ASR_MODEL), device="cpu", compute_type="int8")
    except Exception as e: print("no speech recognition:", e)
    try:
        import torch, librosa
        m = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True)
        def mos(w):
            y, _ = librosa.load(str(w), sr=16000, mono=True); return round(float(m(torch.from_numpy(y).unsqueeze(0), 16000)), 2)
    except Exception as e: print("no naturalness estimate:", e)
    for o in OPTIONS:
        w = wav_of(out, o)
        if not w.exists(): continue
        f = f"host-{o['id']}-{slug(o)}.mp3"
        ff("-i", str(w), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-ac", "1", "-b:a", "128k", str(mp3 / f))
        secs = seconds(w)
        r = dict(option=o["id"], name=o["name"], engine=o["engine"], accent=o["accent"], file=f, seconds=round(secs, 1),
                 words_per_second=round(len(LINE.split()) / secs, 2))
        if asr:
            heard = " ".join(s.text for s in asr.transcribe(str(w), language="fr")[0]).strip()
            r.update(heard=heard, word_error=round(word_error(LINE, heard), 3))
        if mos: r["naturalness_1_to_5"] = mos(w)
        rows.append(r); print(r, flush=True)
    (out / "report.json").write_text(json.dumps(dict(line=LINE, options=rows), indent=1, ensure_ascii=False))
    lines = ["Semaine en Or: French host voice options (same line, same loudness)", "", f"Line: {LINE}", ""]
    for r in rows:
        extra = "".join([f", word errors {r['word_error']:.0%}" if "word_error" in r else "",
                         f", naturalness {r['naturalness_1_to_5']}/5" if "naturalness_1_to_5" in r else ""])
        lines.append(f"  {r['option']} {r['name']} ({r['engine']}, {r['accent']}): {r['file']}, {r['seconds']} s{extra}")
        if r.get("heard"): lines.append(f"     heard: {r['heard']}")
    (out / "report.txt").write_text("\n".join(lines), encoding="utf-8"); print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--engine"); ap.add_argument("--report", action="store_true")
    a = ap.parse_args(); report(a.out) if a.report else run(a.out, a.engine)
