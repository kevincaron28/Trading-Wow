"""The Qwen3-TTS voice worker for media/voices.py (Kevin's Dec 22 voice picks: Grix C, Mags C, Fenwick C).

Runs in its own virtual environment (media/ci/install_anchor_voices.sh puts it in QWEN_PYTHON), so torch and transformers
never touch the packages the renderer uses. It loads Qwen3-TTS 1.7B Base once, makes a locked clone prompt per anchor from
media/assets/voices/<anchor>.mp3 and its words, then reads one JSON request per line on stdin
({"text", "out", "anchor"}), writes the WAV and answers one JSON line ({"ok": true} or {"ok": false, "error"}).
"""
import json, os, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent


LOCK = pathlib.Path(os.environ.get("RUNNER_TEMP") or "/tmp") / "goldcandle-qwen.lock"


def tie_to_parent():
    """Die with the process that started us (Linux PR_SET_PDEATHSIG), so a worker never outlives its show or podcast run."""
    try:
        import ctypes, signal
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGKILL)
        if os.getppid() == 1: os._exit(0)   # the parent already left before the tie was made
    except (OSError, AttributeError): pass


WAIT = 180   # seconds a second worker waits for the first to finish before its caller uses Kokoro instead


def one_at_a_time():
    """Hold a machine-wide lock while the model is in memory: a second worker (another script in the same job) waits for
    the first to exit instead of loading a second 7 GB copy. If the first is still busy after WAIT seconds (for example
    a parent that is waiting on this very script), give up so the caller speaks with Kokoro rather than hang. The lock is
    released when this process ends. Returns the open lock file, or None."""
    import fcntl, time
    f = open(LOCK, "w"); end = time.time() + WAIT
    while True:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); return f
        except BlockingIOError:
            if time.time() > end: f.close(); return None
            time.sleep(2)


def main():
    tie_to_parent()
    held = one_at_a_time()
    if held is None:
        print(json.dumps({"ready": False, "error": "another voice model is still in memory"}), flush=True); return
    # The protocol gets its own copy of stdout; everything the libraries print goes to stderr, so a stray log line can
    # never be read as an answer.
    proto = os.fdopen(os.dup(1), "w", buffering=1); os.dup2(2, 1); sys.stdout = sys.stderr
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    sys.path.insert(0, str(HERE))
    from voices import QWEN_MODEL, REF_TEXT, VOICE_DIR, FR_REF_LINE, french_ref, french_mode   # voices.py imports nothing heavy at module level
    torch.set_num_threads(os.cpu_count() or 4)
    model = Qwen3TTSModel.from_pretrained(QWEN_MODEL, device_map="cpu", dtype=torch.float32)
    prompts = {}
    print(json.dumps({"ready": True}), file=proto, flush=True)
    for raw in sys.stdin:
        try:
            req = json.loads(raw); a = req["anchor"]; lang = req.get("language") or "English"
            # A French line of an anchor with a picked French voice clones that French clip (voices.french_ref), not
            # his English one, unless GOLDCANDLE_FRENCH_VOICE=qwen asks for the older English-clone try.
            fr = lang == "French" and french_mode() != "qwen" and french_ref(a) is not None
            key = (a, "fr") if fr else (a, "en")
            if key not in prompts:
                prompts[key] = (model.create_voice_clone_prompt(ref_audio=str(french_ref(a)), ref_text=FR_REF_LINE) if fr else
                                model.create_voice_clone_prompt(ref_audio=str(VOICE_DIR / f"{a}.mp3"), ref_text=REF_TEXT[a]))
            torch.manual_seed((int.from_bytes(a.encode(), "little") + 7919 * int(req.get("take") or 0)) % 2**31)
            wavs, sr = model.generate_voice_clone(text=req["text"], language=lang, voice_clone_prompt=prompts[key])   # "French" for the French weekly
            sf.write(req["out"], wavs[0], sr)
            print(json.dumps({"ok": True}), file=proto, flush=True)
        except Exception as e:  # noqa: BLE001 - the caller falls back to Kokoro for this line
            print(json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"[:300]}), file=proto, flush=True)


if __name__ == "__main__":
    main()
    # Leave at once on end of input: library threads (tokenizers, download monitors) must not keep a finished worker and its
    # model alive. Dec 22: show runs lost their runner about 14 minutes in, after several workers had piled up.
    sys.stdout.flush(); os._exit(0)
