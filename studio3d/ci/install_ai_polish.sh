#!/usr/bin/env bash
# The free AI script polish (studio3d/script_polish.py): llama.cpp's llama-server (MIT) and a small open model
# (default Qwen2.5-1.5B-Instruct, Apache-2.0, Q4_K_M, about 1.1 GB) on this GitHub runner. Free, no account and no key.
# Any failure leaves GOLDCANDLE_AI_POLISH_SERVER unset, and the show keeps its original script (the pass falls back).
#   AI_DIR                       where the files go (the workflow caches it, so later runs reuse the same binary and model)
#   GOLDCANDLE_AI_POLISH_GGUF    model address (default: Qwen's own GGUF on Hugging Face)
#   GOLDCANDLE_AI_POLISH_SHA256  optional SHA-256 of the model file; checked when set
#   LLAMA_CPP_TAG                optional llama.cpp release tag (default: the latest release, the first time only)
set -u
DIR="${AI_DIR:-$PWD/ai-polish}"
GGUF="${GOLDCANDLE_AI_POLISH_GGUF:-https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf}"
MODEL="$DIR/$(basename "${GGUF%%\?*}")"
mkdir -p "$DIR"
fail() { echo "::warning::AI script polish unavailable ($1); the show keeps its original script"; exit 0; }

server=$(find "$DIR/llama" -name llama-server -type f 2>/dev/null | head -n1)
if [ -z "$server" ]; then
  tag=()
  [ -n "${LLAMA_CPP_TAG:-}" ] && tag=("$LLAMA_CPP_TAG")
  rm -rf "$DIR/llama" "$DIR/dl"; mkdir -p "$DIR/llama" "$DIR/dl"
  # The release's CPU build for Linux x64: a .zip in older releases, a .tar.gz in newer ones (Dec 23: the zip pattern found nothing).
  # Pick the plain CPU build by name (no GPU back end) from the newest release that has one: release file names change, and
  # "latest" can be a release holding only a tag note (Dec 23: nightly-tag.txt alone).
  pick=$(gh api "repos/ggml-org/llama.cpp/releases?per_page=15" 2>/dev/null | python3 -c '
import json, re, sys
want = sys.argv[1] if len(sys.argv) > 1 else ""
for r in json.load(sys.stdin):
    if want and r["tag_name"] != want: continue
    for a in r.get("assets", []):
        n = a["name"]; l = n.lower()
        if "ubuntu" in l and re.search(r"x64|x86_64|amd64", l) and not re.search(r"vulkan|cuda|rocm|hip|sycl|openvino|kompute|musa|arm|aarch64|s390", l) and re.search(r"\.(zip|tar\.gz)$", l):
            print(r["tag_name"], n); sys.exit(0)
' "${LLAMA_CPP_TAG:-}")
  [ -n "$pick" ] || fail "no CPU build for Linux x64 in the recent llama.cpp releases"
  tag=("${pick%% *}"); asset="${pick#* }"
  echo "llama.cpp: ${tag[0]} $asset"
  gh release download "${tag[@]}" -R ggml-org/llama.cpp --pattern "$asset" -D "$DIR/dl" || fail "llama.cpp download"
  for f in "$DIR"/dl/*; do
    case "$f" in
      *.zip) unzip -q "$f" -d "$DIR/llama" ;;
      *.tar.gz) tar -xzf "$f" -C "$DIR/llama" ;;
    esac
  done
  rm -rf "$DIR/dl"
  server=$(find "$DIR/llama" -name llama-server -type f | head -n1)
  [ -n "$server" ] || fail "no llama-server in the release"
fi
chmod +x "$server"
bin=$(dirname "$server")
cat > "$DIR/run-server.sh" <<EOF
#!/usr/bin/env bash
export LD_LIBRARY_PATH="$bin\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}"
exec "$server" "\$@"
EOF
chmod +x "$DIR/run-server.sh"
"$DIR/run-server.sh" --version >/dev/null 2>&1 || fail "llama-server does not start on this runner"

if [ ! -s "$MODEL" ]; then
  curl -fsSL --retry 3 -o "$MODEL.part" "$GGUF" && mv "$MODEL.part" "$MODEL" || fail "model download"
fi
if [ -n "${GOLDCANDLE_AI_POLISH_SHA256:-}" ]; then
  printf '%s  %s\n' "$GOLDCANDLE_AI_POLISH_SHA256" "$MODEL" | sha256sum -c --quiet || { rm -f "$MODEL"; fail "model checksum"; }
fi
# One request at a time, a small context, every core; the pass starts and stops this server itself (script_polish.ask_model)
echo "GOLDCANDLE_AI_POLISH_SERVER=$DIR/run-server.sh -m $MODEL --host 127.0.0.1 --port 8091 -c 4096 -np 1 -t $(nproc)" >> "${GITHUB_ENV:-/dev/null}"
echo "AI script polish ready: $(basename "$MODEL"), $("$DIR/run-server.sh" --version 2>&1 | grep -m1 -i version)"
