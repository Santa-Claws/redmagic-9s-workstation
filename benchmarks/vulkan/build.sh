#!/bin/bash
set -euo pipefail
src=$(realpath "$(dirname "$0")")
headers=${1:?Vulkan include directory}
out=${2:?Output directory}
mkdir -p "$out"
glslc -mfmt=c "$src/verify.comp" -o "$out/words.inc"
printf 'static const uint32_t shader[] =\n#include "words.inc"\n;\n' > "$out/shader.h"
opts=(-Wall -Werror -O2 -fPIC -shared -I"$headers" -I"$out" "$src/check.c")
clang "${opts[@]}" -o "$out/host.so"
python "$src/run.py" libvulkan.so.1 "$out/host.so"
arm=(clang --target=aarch64-linux-android30 -ffreestanding -nostdlib -fuse-ld=lld)
# Link-only placeholder records the Termux loader SONAME. Never deploy it.
"${arm[@]}" -shared -Wl,-soname,libvulkan.so.1 -x c /dev/null -o "$out/link-only.so"
"${arm[@]}" "${opts[@]}" -Wl,--no-as-needed "$out/link-only.so" -o "$out/check.so"
cp "$src/run.py" "$out/gpu-test.py"
