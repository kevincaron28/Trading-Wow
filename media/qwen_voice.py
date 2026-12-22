"""The Qwen3-TTS voice worker for media/voices.py (Kevin's Dec 22 voice picks: Grix C, Mags C, Fenwick C).

Runs in its own virtual environment (media/ci/install_anchor_voices.sh puts it in QWEN_PYTHON), so torch and transformers
never touch the packages the renderer uses. It loads Qwen3-TTS 1.7B Base once, makes a locked clone prompt per anchor from
media/assets/voices/<anchor>.mp3 and its words, then reads one JSON request per line on stdin
({"text", "out", "anchor"}), writes the WAV and answers one JSON line ({"ok": true} or {"ok": false, "error"}).
"""
import json, os, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent


def main():
    # The protocol gets its own copy of stdout; everything the libraries print goes to stderr, so a stray log line can
    # never be read as an answer.
    proto = os.fdopen(os.dup(1), "w", buffering=1); os.dup2(2, 1); sys.stdout = sys.stderr
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    sys.path.insert(0, str(HERE))
    from voices import QWEN_MODEL, REF_TEXT, VOICE_DIR   # voices.py imports nothing heavy at module level
    torch.set_num_threads(os.cpu_count() or 4)
    model = Qwen3TTSModel.from_pretrained(QWEN_MODEL, device_map="cpu", dtype=torch.float32)
    prompts = {}
    print(json.dumps({"ready": True}), file=proto, flush=True)
    for raw in sys.stdin:
        try:
            req = json.loads(raw); a = req["anchor"]
            if a not in prompts:
                prompts[a] = model.create_voice_clone_prompt(ref_audio=str(VOICE_DIR / f"{a}.mp3"), ref_text=REF_TEXT[a])
            torch.manual_seed(int.from_bytes(a.encode(), "little") % 2**31)
            wavs, sr = model.generate_voice_clone(text=req["text"], language="English", voice_clone_prompt=prompts[a])
            sf.write(req["out"], wavs[0], sr)
            print(json.dumps({"ok": True}), file=proto, flush=True)
        except Exception as e:  # noqa: BLE001 - the caller falls back to Kokoro for this line
            print(json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"[:300]}), file=proto, flush=True)


if __name__ == "__main__":
    main()
