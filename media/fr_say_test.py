"""Which spelling makes Grix's French voice say "hausse" and "Saphir" right (Semaine en Or, media/voices.SAY_FR).

The private sample of Dec 24 had "hausse" heard as "house" and "Saphir" as "s'affaire". This speaks the same show lines
with a few spellings, in the merged voice (Qwen3-TTS Base cloning media/assets/voices/fr/grix.mp3), two takes each, and a
French recogniser says which spelling it hears as the real word most often. Only what the voice reads changes; captions
keep the real words. Nothing posts anywhere.

Usage: QWEN python fr_say_test.py make OUT; python fr_say_test.py score OUT
"""
import json, os, pathlib, re, sys, unicodedata

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
LINES = ["{H} de 81 pour cent cette semaine : {S} bleu.", "La plus forte {h} de la semaine, maintenant à 12 pièces d'or et 40 d'argent.",
         "{S} bleu est en {h} de 81 pour cent cette semaine."]
HS = ["hausse", "hôsse", "ôsse", "osse", "hosse"]
SS = ["Saphir", "Saffir", "Safir", "Saphire"]
SEEDS = (3, 13)


def variants():
    out = []
    for h in HS:
        out.append(("h-" + h, [l.format(H=h.capitalize(), h=h, S="Saphir") for l in LINES]))
    for s in SS[1:]:
        out.append(("s-" + s, [l.format(H="Hausse", h="hausse", S=s) for l in LINES]))
    return out


def fold(t): return unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()


def make(out):
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    from voices import FR_REF_LINE, VOICE_DIR
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(os.cpu_count() or 4)
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-Base", device_map="cpu", dtype=torch.float32)
    p = m.create_voice_clone_prompt(ref_audio=str(VOICE_DIR / "fr" / "grix.mp3"), ref_text=FR_REF_LINE)
    for name, lines in variants():
        for i, line in enumerate(lines):
            for seed in SEEDS:
                torch.manual_seed(seed)
                w, sr = m.generate_voice_clone(text=line, language="French", voice_clone_prompt=p)
                sf.write(str(out / f"{name}-{i}-{seed}.wav"), w[0], sr)
        print("made", name, flush=True)


def score(out):
    from faster_whisper import WhisperModel
    asr = WhisperModel("small", device="cpu", compute_type="int8"); out = pathlib.Path(out); rows = {}
    for name, lines in variants():
        want = "hausse" if name.startswith("h-") else "saphir"
        hits = tot = 0; heard = []
        for i, line in enumerate(lines):
            if want not in fold(LINES[i]).replace("{h}", "hausse").replace("{s}", "saphir"): continue
            for seed in SEEDS:
                f = out / f"{name}-{i}-{seed}.wav"
                if not f.exists(): continue
                t = " ".join(s.text for s in asr.transcribe(str(f), language="fr")[0]).strip(); heard.append(t)
                hits += want in fold(t); tot += 1
        rows[name] = dict(heard_right=f"{hits}/{tot}", heard=heard)
        print(name, rows[name]["heard_right"], "|", " / ".join(heard), flush=True)
    (out / "say-test.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    {"make": make, "score": score}[sys.argv[1]](sys.argv[2])
