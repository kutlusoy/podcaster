#!/usr/bin/env bash
# Build the C++ runtime and download its weights.
# Usage: scripts/setup_cpp.sh [auto|metal|cuda|vulkan|cpu] [Q8_0|F16]
set -euo pipefail

cd "$(dirname "$0")/.."
target="${1:-auto}"
quant="${2:-Q8_0}"

if [ "$target" = auto ]; then
  if [ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ]; then target=metal
  elif command -v nvidia-smi >/dev/null; then target=cuda
  elif command -v glslc >/dev/null; then target=vulkan
  else target=cpu
  fi
fi

case "$target" in
  metal) flags="-DGGML_METAL=ON" ;;
  cuda) flags="-DGGML_CUDA=ON" ;;
  vulkan) flags="-DGGML_VULKAN=ON" ;;
  cpu) flags="-DGGML_METAL=OFF" ;;
  *) echo "unknown target: $target" >&2; exit 1 ;;
esac
case "$quant" in Q8_0|F16) ;; *) echo "unknown quantization: $quant" >&2; exit 1 ;; esac

for tool in git cmake curl; do
  command -v "$tool" >/dev/null || { echo "missing: $tool" >&2; exit 1; }
done

# Pinned so an upstream change cannot alter the build unnoticed.
commit=47bc1885be04786a5bc4f117a7dc3ad9961eeb0b
src=third_party/llama.cpp-omni
if [ ! -d "$src/.git" ]; then
  git init -q "$src"
  git -C "$src" remote add origin https://github.com/tc-mb/llama.cpp-omni.git
fi
git -C "$src" fetch -q --depth 1 origin "$commit"
git -C "$src" checkout -q "$commit"

cmake -S "$src" -B "third_party/build-$target" -DCMAKE_BUILD_TYPE=Release $flags
cmake --build "third_party/build-$target" --target voxcpm2-cli -j "$(getconf _NPROCESSORS_ONLN)"

mkdir -p models
url=https://huggingface.co/DennisHuang648/VoxCPM2-GGUF/resolve/main
for file in "VoxCPM2-BaseLM-$quant.gguf" VoxCPM2-Acoustic-F16.gguf; do
  [ -f "models/$file" ] && continue
  curl -fL --retry 5 --retry-delay 30 -C - -o "models/$file.part" "$url/$file"
  mv "models/$file.part" "models/$file"
done

echo "done: cpp-$target"
