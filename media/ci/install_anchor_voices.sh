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
exit 0
