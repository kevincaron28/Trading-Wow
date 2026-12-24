"""Mags's French voice for the French podcast (media/podcast_fr.py), two or three options for Kevin to pick from.

Kevin, Dec 24: "we create podcast in french and english two shows". Grix already has his Quebec goblin voice (Kevin's pick
of Dec 23, "dock boss"). A second host needs his own, made the same way (media/goblin_fr.py): the words and accent of a
Quebec clone (a CC0 Common Voice volunteer, round 3), in the voice colour of a goblin. New here: the colour of Mags's own
English voice (media/assets/voices/mags.mp3, Kevin's pick of Dec 22), so he sounds like himself speaking Québécois.

  MAGS-E   the trader's accent (E) in Mags's own colour
  MAGS-H   the storyteller's accent (H) in Mags's own colour
  TAVERNE  the storyteller goblin Kevin heard on Dec 23 (H in its own goblin colour)

Each option is first a reference clip saying voices.FR_REF_LINE, then, as every podcast line is made, Qwen3-TTS Base clones
it to read one of Mags's own podcast lines, so what Kevin hears is what the show would sound like. A French recogniser
scores every take; the clearest is kept. Nothing posts anywhere.

Usage: fr_cohost.py convert IN OUT   (OpenVoice environment; IN: src-E/H.mp3, tgt-mags.mp3, tgt-H.mp3)
       fr_cohost.py refs IN OUT      (tone, loudness, word check; keeps the clearer strength of each option)
       fr_cohost.py read OUT         (Qwen environment)      fr_cohost.py report OUT
"""
from __future__ import annotations
import json, os, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import goblin_fr as G  # noqa: E402

G.CLIPS = [("MAGS-E", "E", "mags", "mags", "Mags, accent du marchand"),
           ("MAGS-H", "H", "mags", "mags", "Mags, accent du conteur"),
           ("TAVERNE", "H", "H", "mags", "Mags, conteur de la taverne")]
TAUS = ("0.1", "0.3")
SEEDS = (3, 17, 41)
SAMPLE = ("Salut tout le monde, ici Mags. Cette semaine, le Lotus noir a perdu plus de la moitié de son prix. "
          "Il s'en vend quand même environ mille quatre cents par jour. Au bureau du raid, on a sorti les calepins.")


def asr():
    from faster_whisper import WhisperModel
    m = WhisperModel(os.environ.get("ASR_MODEL", "small"), device="cpu", compute_type="int8")
    return lambda w: " ".join(x.text for x in m.transcribe(str(w), language="fr")[0]).strip()


def pitch(wav):
    from quebec_refs import ff_read, measure
    f0, _ = measure(ff_read(wav)); return round(f0) if f0 else None


def convert(inp, out):
    for t in TAUS: G.TAU = float(t); G.convert(inp, pathlib.Path(out) / f"tau-{t}")


def refs(inp, out):
    out = pathlib.Path(out); best = {}
    for t in TAUS:
        G.TAU = float(t); G.report(inp, out / f"tau-{t}")
        for r in json.loads((out / f"tau-{t}" / "report.json").read_text())["clips"]:
            r["tau"] = t
            if r["clip"] not in best or r.get("word_error", 1) < best[r["clip"]].get("word_error", 1): best[r["clip"]] = r
    (out / "refs").mkdir(exist_ok=True)
    for cid, r in best.items():
        (out / "refs" / f"{cid}.mp3").write_bytes((out / f"tau-{r['tau']}" / "mp3" / r["file"]).read_bytes())
    (out / "refs" / "refs.json").write_text(json.dumps(best, indent=1, ensure_ascii=False))


def read(out):
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    from voices import QWEN_MODEL, FR_REF_LINE, fr_say
    out = pathlib.Path(out); (out / "takes").mkdir(exist_ok=True); torch.set_num_threads(os.cpu_count() or 4)
    model = Qwen3TTSModel.from_pretrained(QWEN_MODEL, device_map="cpu", dtype=torch.float32)
    for ref in sorted((out / "refs").glob("*.mp3")):
        wav = out / "takes" / f"ref-{ref.stem}.wav"; G.wav(ref, wav, 24000)
        prompt = model.create_voice_clone_prompt(ref_audio=str(wav), ref_text=FR_REF_LINE)
        for seed in SEEDS:
            torch.manual_seed(seed)
            y, sr = model.generate_voice_clone(text=fr_say(SAMPLE), language="French", voice_clone_prompt=prompt)
            sf.write(str(out / "takes" / f"{ref.stem}-{seed}.wav"), y[0], sr); print(ref.stem, seed, len(y[0]) / sr, flush=True)


def report(out):
    from voice_options_fr import word_error, seconds
    out = pathlib.Path(out); (out / "mp3").mkdir(exist_ok=True); hear = asr(); rows = []
    for cid, *_, name in G.CLIPS:
        takes = []
        for w in sorted((out / "takes").glob(f"{cid}-*.wav")):
            h = hear(w); takes.append(dict(take=w.stem, seconds=round(seconds(w), 1), heard=h, word_error=round(word_error(SAMPLE.replace("mille quatre cents", "1400"), h.replace("1 400", "1400")), 3)))
        if not takes: continue
        b = min(takes, key=lambda t: t["word_error"])
        G.ff("-i", str(out / "takes" / f"{b['take']}.wav"), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-ac", "1", "-b:a", "128k", str(out / "mp3" / f"{cid}.mp3"))
        rows.append(dict(option=cid, name=name, pitch_hz=pitch(out / "mp3" / f"{cid}.mp3"), **b, others=[t["word_error"] for t in takes if t is not b]))
    (out / "report.json").write_text(json.dumps(dict(line=SAMPLE, options=rows), indent=1, ensure_ascii=False)); print(json.dumps(rows, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    dict(convert=convert, refs=refs, read=read, report=report)[sys.argv[1]](*sys.argv[2:])
