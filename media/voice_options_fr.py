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

# Round 1 (Dec 23, run 51433998958): A today's Kokoro blend, B Quebec showman, C France radio host, D Quebec old
# auctioneer. Kevin then (Dec 23 3:55 PM): "render voices quebecois if possible and goblin or wow themed", "make sound natural
# also not robotic". So round 2 is Quebec only, each a goblin of WoW: Forever's own goblin towns, described as an everyday
# talker (no announcer voice, no cartoon), and each made with several seeds: the report keeps the take a French recogniser
# hears best (then the most natural), so a garbled or stiff take never reaches Kevin.
ROUND1 = [
    dict(id="A", name="Grix en français (aujourd'hui)", engine="kokoro", anchor="grix", accent="France (Kokoro)"),
    dict(id="B", name="Bonimenteur de Baie-du-Butin", engine="qwen", accent="Québec", seed=11),
    dict(id="C", name="Animateur radio de Gadgetzan", engine="qwen", accent="France", seed=23),
    dict(id="D", name="Vieux crieur d'encan", engine="qwen", accent="Québec", seed=37),
]
NATURAL = ("Natural, relaxed everyday speech with real breathing and small pauses, like talking to a friend across a "
           "counter, not a voice-over announcer, not robotic, not cartoonish.")
ROUND2 = [
    dict(id="E", name="Marchand de Cabestan", engine="qwen", accent="Québec (Montréal)", seeds=(5, 17, 29),
         instruct="A sly goblin trader from a busy port town who runs a weekly market show, a man in his thirties speaking "
                  "French with a clear, natural Québécois accent from Montréal. Mid-pitched, a little nasal, quick and "
                  "witty, a grin in his voice. " + NATURAL),
    dict(id="F", name="Gouailleur de Gadgetzan", engine="qwen", accent="Québec (joual)", seeds=(7, 19, 31),
         instruct="A cheeky young goblin hustler from a desert trading town, a man in his twenties speaking French with a "
                  "strong, casual Québécois accent, a bit of joual in the vowels. Bright and lively, fast but easy, laughs "
                  "a little between words. " + NATURAL),
    dict(id="G", name="Contremaître de Baie-du-Butin", engine="qwen", accent="Québec (Saguenay)", seeds=(3, 13, 41),
         instruct="A gruff but friendly goblin dock boss who counts every coin, a man in his fifties speaking French with a "
                  "warm, rough Québécois accent from Saguenay–Lac-Saint-Jean. Lower voice with some gravel, steady and "
                  "confident, a low chuckle. " + NATURAL),
    dict(id="H", name="Conteur de la taverne", engine="qwen", accent="Québec (ville de Québec)", seeds=(2, 23, 37),
         instruct="A goblin storyteller who tells the week's market news in a tavern, a man in his forties speaking French "
                  "with a gentle, natural Québécois accent from Québec City. Warm mid-low voice, smooth, unhurried but "
                  "lively, amused. " + NATURAL),
]
# Round 3. Kevin, Dec 23 5:01 PM: "love rhe voices but they all have a french france accent". VoiceDesign can't hold a
# Quebec accent, so round 3 clones real Quebec French voices: one CC0 Common Voice clip per goblin, picked by
# media/quebec_refs.py by pitch and pace to fit the same four goblins Kevin liked, and Qwen3-TTS 1.7B Base clones each
# (it keeps the reference's accent). Three takes each, the best kept, as in round 2.
OPTIONS = [
    dict(id="E", name="Marchand de Cabestan", engine="clone", accent="Québec (Common Voice)", seeds=(5, 17, 29)),
    dict(id="F", name="Gouailleur de Gadgetzan", engine="clone", accent="Québec (Common Voice)", seeds=(7, 19, 31)),
    dict(id="G", name="Contremaître de Baie-du-Butin", engine="clone", accent="Québec (Common Voice)", seeds=(3, 13, 41)),
    dict(id="H", name="Conteur de la taverne", engine="clone", accent="Québec (Common Voice)", seeds=(2, 23, 37)),
]
ASR_MODEL = "small"


def ff(*args):
    sp.run(["ffmpeg", "-y", "-v", "error", *args], check=True, timeout=300)


def wav_of(out, o, seed=None):
    return pathlib.Path(out) / "wav" / (f"host-{o['id']}.wav" if seed is None else f"host-{o['id']}-take{seed}.wav")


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
def qwen(text, wav, o, seed=None):
    global _qw
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(os.cpu_count() or 4)
    if _qw is None: _qw = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.float32)
    torch.manual_seed(o.get("seed", 0) if seed is None else seed)
    wavs, sr = _qw.generate_voice_design(text=text, language="French", instruct=o["instruct"])
    tmp = wav.with_suffix(".raw.wav"); sf.write(str(tmp), wavs[0], sr)
    ff("-i", str(tmp), "-ar", "48000", "-ac", "2", str(wav)); tmp.unlink(missing_ok=True)


_qb = None
def clone(text, wav, o, seed, out):
    """Qwen3-TTS Base cloning the option's Quebec reference (media/quebec_refs.py wrote OUT/refs/<id>.wav and its words)."""
    global _qb
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    refs = pathlib.Path(out) / "refs"; meta = json.loads((refs / "refs.json").read_text())["picks"][o["id"]]
    torch.set_num_threads(os.cpu_count() or 4)
    if _qb is None: _qb = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cpu", dtype=torch.float32)
    prompt = _qb.create_voice_clone_prompt(ref_audio=str(refs / meta["ref"]), ref_text=meta["text"])
    torch.manual_seed(seed)
    wavs, sr = _qb.generate_voice_clone(text=text, language="French", voice_clone_prompt=prompt)
    tmp = wav.with_suffix(".raw.wav"); sf.write(str(tmp), wavs[0], sr)
    ff("-i", str(tmp), "-ar", "48000", "-ac", "2", str(wav)); tmp.unlink(missing_ok=True)


def run(out, engine):
    (pathlib.Path(out) / "wav").mkdir(parents=True, exist_ok=True); log = {}
    only = set(filter(None, os.environ.get("QC_ONLY", "").split(",")))
    for o in (o for o in OPTIONS if o["engine"] == engine and (not only or o["id"] in only)):
        for seed in o.get("seeds") or (None,):
            t0 = time.time(); k = o["id"] + ("" if seed is None else f"-take{seed}")
            try:
                if engine == "kokoro": kokoro(LINE, wav_of(out, o), o)
                elif engine == "clone": clone(LINE, wav_of(out, o, seed), o, seed, out)
                else: qwen(LINE, wav_of(out, o, seed), o, seed)
                log[k] = dict(ok=True, seconds_to_make=round(time.time() - t0, 1))
            except Exception as e:  # one option failing must not hide the others
                log[k] = dict(ok=False, error=f"{type(e).__name__}: {e}"[:300])
            print(k, log[k], flush=True)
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
        takes = []
        for seed in o.get("seeds") or (None,):
            w = wav_of(out, o, seed)
            if not w.exists(): continue
            secs = seconds(w); t = dict(seed=seed, wav=w, seconds=round(secs, 1), words_per_second=round(len(LINE.split()) / secs, 2))
            if asr:
                t["heard"] = " ".join(x.text for x in asr.transcribe(str(w), language="fr")[0]).strip()
                t["word_error"] = round(word_error(LINE, t["heard"]), 3)
            if mos: t["naturalness_1_to_5"] = mos(w)
            # a normal speaking rate only (2.2 to 3.8 words a second): a take that runs on or rushes is never kept
            t["ok_rate"] = 2.2 <= t["words_per_second"] <= 3.8
            takes.append(t)
        if not takes: continue
        best = min(takes, key=lambda t: (not t["ok_rate"], round(t.get("word_error", 0), 2), -t.get("naturalness_1_to_5", 0)))
        f = f"host-{o['id']}-{slug(o)}.mp3"
        ff("-i", str(best["wav"]), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-ac", "1", "-b:a", "128k", str(mp3 / f))
        r = dict(option=o["id"], name=o["name"], engine=o["engine"], accent=o["accent"], file=f, take=best["seed"],
                 **{k: v for k, v in best.items() if k not in ("wav", "seed", "ok_rate")},
                 takes=[{k: v for k, v in t.items() if k != "wav"} for t in takes])
        rf = pathlib.Path(out) / "refs" / "refs.json"
        if o["engine"] == "clone" and rf.exists():   # where the Quebec voice came from (CC0 Common Voice clip)
            pick = json.loads(rf.read_text())["picks"].get(o["id"], {}); r["reference"] = {k: pick.get(k) for k in ("file", "text", "pitch_hz", "seconds")}
            ref = pathlib.Path(out) / "refs" / f"{o['id']}.wav"
            if ref.exists(): ff("-i", str(ref), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-ac", "1", "-b:a", "128k", str(mp3 / f"reference-{o['id']}.mp3"))
        rows.append(r); print({k: v for k, v in r.items() if k != "takes"}, flush=True)
    (out / "report.json").write_text(json.dumps(dict(line=LINE, options=rows), indent=1, ensure_ascii=False))
    lines = ["Semaine en Or: French host voice options (same line, same loudness)", "", f"Line: {LINE}", ""]
    for r in rows:
        extra = "".join([f", word errors {r['word_error']:.0%}" if "word_error" in r else "",
                         f", naturalness {r['naturalness_1_to_5']}/5" if "naturalness_1_to_5" in r else ""])
        lines.append(f"  {r['option']} {r['name']} ({r['engine']}, {r['accent']}): {r['file']}, {r['seconds']} s{extra}"
                     + (f", best of {len(r['takes'])} takes" if len(r['takes']) > 1 else ""))
        if r.get("heard"): lines.append(f"     heard: {r['heard']}")
    (out / "report.txt").write_text("\n".join(lines), encoding="utf-8"); print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--engine"); ap.add_argument("--report", action="store_true")
    a = ap.parse_args(); report(a.out) if a.report else run(a.out, a.engine)
