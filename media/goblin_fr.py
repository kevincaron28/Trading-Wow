"""Goblin voices with a Quebec accent for Semaine en Or (media/french.py): the accent of a real Quebec speaker, the timbre of
a goblin.

Kevin, Dec 23: the VoiceDesign goblin voices (round 2) "love rhe voices but they all have a french france accent"; the
Quebec clones of round 3 (real Quebec volunteers, CC0 Common Voice) "alot better but they dont fit a goblin". So round 4
keeps what each round got right: the words, rhythm and accent come from the round-3 Quebec clone, and only the voice's
colour (timbre) is changed to a goblin's with OpenVoice V2's tone colour converter (MyShell, MIT licence, code and
weights). It changes who seems to be speaking, not how the words are said, so the Quebec accent and the timing stay.

Clips made (same French line, same loudness):
  E, F, G, H   each Quebec clone in the colour of the round-2 goblin voice of the same name (the ones Kevin liked)
  GRIX-E, GRIX-H   the clearest and the most natural Quebec clone in the colour of Grix's own English voice
                   (media/assets/voices/grix.mp3), so Kevin can hear Grix himself speak Québécois
Each clip also gets the light tone touch its English goblin has (voices.PROFILES fx), and a French recogniser checks the
words are still clear. Nothing posts anywhere.

Usage: python goblin_fr.py convert|report IN OUT, where IN holds src-<id>.mp3 (Quebec clones) and tgt-<id>.mp3 (goblin colours).
"""
from __future__ import annotations
import json, os, pathlib, subprocess as sp, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from voices import FR_REF_LINE as LINE, PROFILES  # noqa: E402

# (clip id, Quebec clone it speaks with, goblin colour it takes, the English goblin whose tone touch it gets, name)
CLIPS = [
    ("E", "E", "E", "grix", "Marchand de Cabestan"),
    ("F", "F", "F", "zip", "Gouailleur de Gadgetzan"),
    ("G", "G", "G", "mags", "Contremaître de Baie-du-Butin"),
    ("H", "H", "H", "grix", "Conteur de la taverne"),
    ("GRIX-E", "E", "grix", "grix", "Grix lui-même (accent du marchand)"),
    ("GRIX-H", "H", "grix", "grix", "Grix lui-même (accent du conteur)"),
]
TAU = float(os.environ.get("OV_TAU", "0.3"))


def ff(*a): sp.run(["ffmpeg", "-y", "-v", "error", *a], check=True, timeout=300)


def wav(src, dst, sr=22050):
    ff("-i", str(src), "-ar", str(sr), "-ac", "1", str(dst)); return dst


def convert(inp, out):
    """Tone colour conversion with OpenVoice V2 (run in its own environment: OPENVOICE_PYTHON)."""
    import torch
    from huggingface_hub import hf_hub_download
    from openvoice.api import ToneColorConverter
    cfg = hf_hub_download("myshell-ai/OpenVoiceV2", "converter/config.json")
    ckpt = hf_hub_download("myshell-ai/OpenVoiceV2", "converter/checkpoint.pth")
    torch.set_num_threads(os.cpu_count() or 4)
    # The converter always loads its audio watermark model (wavmark) at start; these clips are private review clips, so
    # a stand-in module skips that download, and the converter is told it has no watermark model (it then adds none).
    import types
    class _NoMark:
        def to(self, *_): return self
    sys.modules.setdefault("wavmark", types.SimpleNamespace(load_model=lambda *a, **k: _NoMark()))
    tc = ToneColorConverter(cfg, device="cpu"); tc.watermark_model = None; tc.load_ckpt(ckpt)
    inp, out = pathlib.Path(inp), pathlib.Path(out); work = out / "work"; work.mkdir(parents=True, exist_ok=True)
    se = {}
    def emb(kind, i):
        if (kind, i) not in se:
            w = wav(inp / f"{kind}-{i}.mp3", work / f"{kind}-{i}.wav")
            se[(kind, i)] = tc.extract_se([str(w)])
        return se[(kind, i)]
    log = {}
    for cid, s, t, _, _ in CLIPS:
        if not (inp / f"src-{s}.mp3").exists() or not (inp / f"tgt-{t}.mp3").exists():
            log[cid] = dict(ok=False, error="missing source or colour clip"); continue
        try:
            src_w = wav(inp / f"src-{s}.mp3", work / f"src-{s}.wav")
            tc.convert(audio_src_path=str(src_w), src_se=emb("src", s), tgt_se=emb("tgt", t), output_path=str(work / f"{cid}.raw.wav"), tau=TAU)
            log[cid] = dict(ok=True)
        except Exception as e:  # one clip failing must not hide the others
            log[cid] = dict(ok=False, error=f"{type(e).__name__}: {e}"[:300])
        print(cid, log[cid], flush=True)
    (out / "make-convert.json").write_text(json.dumps(log, indent=1))


def report(inp, out):
    """Tone touch, loudness, MP3s and a French word check for every converted clip (and its Quebec source, to compare)."""
    from voice_options_fr import word_error, seconds
    inp, out = pathlib.Path(inp), pathlib.Path(out); work = out / "work"; mp3 = out / "mp3"; mp3.mkdir(parents=True, exist_ok=True)
    asr = None
    try:
        from faster_whisper import WhisperModel
        asr = WhisperModel(os.environ.get("ASR_MODEL", "small"), device="cpu", compute_type="int8")
    except Exception as e: print("no speech recognition:", e)
    heard = lambda w: " ".join(x.text for x in asr.transcribe(str(w), language="fr")[0]).strip() if asr else ""
    rows = []
    for cid, s, t, eng, name in CLIPS:
        raw = work / f"{cid}.raw.wav"
        if not raw.exists(): continue
        f = f"goblin-{cid}.mp3"
        ff("-i", str(raw), "-af", f"{PROFILES[eng]['fx']},alimiter=limit=0.89:level=disabled,loudnorm=I=-16:TP=-1.5:LRA=11",
           "-ar", "44100", "-ac", "1", "-b:a", "128k", str(mp3 / f))
        r = dict(clip=cid, name=name, quebec_voice=s, goblin_colour=t, file=f, seconds=round(seconds(mp3 / f), 1))
        if asr:
            h = heard(mp3 / f); hs = heard(inp / f"src-{s}.mp3")
            r.update(heard=h, word_error=round(word_error(LINE, h), 3), quebec_source_word_error=round(word_error(LINE, hs), 3))
        rows.append(r); print(r, flush=True)
    (out / "report.json").write_text(json.dumps(dict(line=LINE, tau=TAU, clips=rows), indent=1, ensure_ascii=False))
    lines = ["Semaine en Or: Quebec accent, goblin colour (OpenVoice V2 tone colour, MIT)", "", f"Line: {LINE}", ""]
    for r in rows:
        we = f", word errors {r['word_error']:.0%} (Quebec source {r['quebec_source_word_error']:.0%})" if "word_error" in r else ""
        lines.append(f"  {r['clip']} {r['name']}: Quebec voice {r['quebec_voice']} in colour {r['goblin_colour']}, {r['file']}, {r['seconds']} s{we}")
        if r.get("heard"): lines.append(f"     heard: {r['heard']}")
    (out / "report.txt").write_text("\n".join(lines), encoding="utf-8"); print("\n".join(lines))


if __name__ == "__main__":
    cmd, inp, out = sys.argv[1], sys.argv[2], sys.argv[3]
    convert(inp, out) if cmd == "convert" else report(inp, out)
