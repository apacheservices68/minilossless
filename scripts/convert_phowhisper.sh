#!/bin/bash
# Author: Banh Vinh (@apacheservices68)
# 12092026 One-off: convert the official vinai/PhoWhisper-medium (BSD-3) to a CTranslate2 int8 model for faster-whisper.
# 12092026 Uses a throw-away venv for torch/transformers, so nothing is added to the app's requirements.
# 12092026 Needs ~6 GB of free RAM and downloads ~3 GB (kept in the Hugging Face cache). Output is ~770 MB.
set -e
OUT="${1:-${XDG_CACHE_HOME:-$HOME/.cache}/minilossless/models/phowhisper-medium-int8}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

python3 -m venv "$WORK/venv"
"$WORK/venv/bin/pip" install -q torch --index-url https://download.pytorch.org/whl/cpu
"$WORK/venv/bin/pip" install -q transformers ctranslate2 sentencepiece
"$WORK/venv/bin/ct2-transformers-converter" \
    --model vinai/PhoWhisper-medium \
    --output_dir "$OUT" \
    --quantization int8 \
    --copy_files tokenizer.json preprocessor_config.json
echo "Done: $OUT"
