#!/bin/sh
set -eu
folder=${BENCH_MODEL_DIR:-.models/miniLM}
mkdir -p "$folder"
base=https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2/resolve/233902d25c440f23af6f7d6e94d2946bac0bee0a
fetch_verified() {
  dest="$folder/$1"
  if [ -f "$dest" ] && [ "$(shasum -a 256 "$dest" | cut -d' ' -f1)" = "$3" ]; then
    return
  fi
  curl -fsSL --retry 3 --max-time 480 --speed-limit 2000 --speed-time 30 "$base/$2?download=true" -o "$dest.part"
  [ "$(shasum -a 256 "$dest.part" | cut -d' ' -f1)" = "$3" ] || { echo "Checksum failure for $dest" >&2; exit 1; }
  mv "$dest.part" "$dest"
}
fetch_verified tokenizer.json tokenizer.json d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66
fetch_verified int8.onnx onnx/model_qint8_arm64.onnx 3573b6b9593cb2f75987a31815d409ca3dd8808629118fd20451bb1a5d90cec7
