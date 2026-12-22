#!/usr/bin/env bash
# Anchor voices for GoldCandle (media/voices.py): Kokoro-82M (Apache-2.0) through kokoro-onnx (MIT).
# Free, offline, no account or key. Files are pinned to the kokoro-onnx GitHub release and checked by SHA-256.
# Any failure leaves KOKORO_* unset, and narration falls back to the Piper voice with each anchor's effects.
set -u
REL=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
DIR="$PWD/voices/kokoro"
mkdir -p "$DIR"
if pip install -q 'kokoro-onnx==0.6.1' 'soundfile>=0.12' \
  && curl -fsSL --retry 3 -o "$DIR/kokoro.onnx" "$REL/kokoro-v1.0.int8.onnx" \
  && curl -fsSL --retry 3 -o "$DIR/voices.bin" "$REL/voices-v1.0.bin" \
  && printf '%s  %s\n' 6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb "$DIR/kokoro.onnx" \
                       bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d "$DIR/voices.bin" | sha256sum -c --quiet
then
  { echo "KOKORO_MODEL=$DIR/kokoro.onnx"; echo "KOKORO_VOICES=$DIR/voices.bin"; } >> "${GITHUB_ENV:-/dev/null}"
  echo "Anchor voices ready (Kokoro-82M)"
else
  echo "::warning::Anchor voices unavailable; narration uses the Piper voice with anchor effects"
fi
# Kevin's Dec 22 picks: Grix, Mags and Fenwick speak with Qwen3-TTS (Apache-2.0), cloned from media/assets/voices/*.mp3,
# in its own virtual environment so torch never touches the renderer's packages (media/qwen_voice.py). Any failure leaves
# QWEN_PYTHON unset, and those three anchors fall back to their Kokoro voices. GOLDCANDLE_QWEN=0 skips it.
if [ "${GOLDCANDLE_QWEN:-1}" != "0" ]; then
  Q="$PWD/voices/qwen"
  if python3 -m venv "$Q" \
    && "$Q/bin/pip" install -q torch torchaudio --index-url https://download.pytorch.org/whl/cpu \
    && "$Q/bin/pip" install -q 'qwen-tts>=0.1' soundfile \
    && "$Q/bin/python" -c "import qwen_tts"
  then
    echo "QWEN_PYTHON=$Q/bin/python" >> "${GITHUB_ENV:-/dev/null}"
    echo "Picked anchor voices ready (Qwen3-TTS clones for Grix, Mags and Fenwick)"
  else
    echo "::warning::Qwen voices unavailable; Grix, Mags and Fenwick use their Kokoro voices"
  fi
fi
exit 0
