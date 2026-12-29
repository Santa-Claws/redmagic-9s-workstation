#!/usr/bin/env bash
set -euo pipefail
src=$(realpath "$(dirname "$0")")
sdk=$(realpath "$1")
out=$(realpath "$2")
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
glslc -mfmt=c "$src/verify.comp" -o "$tmp/words.inc"
printf 'static const uint32_t shader[] =\n#include "words.inc"\n;\n' > "$tmp/shader.h"
clang --target=aarch64-linux-gnu -ffreestanding -nostdlib -fuse-ld=lld -fPIE -pie \
    -Wl,--dynamic-linker=/lib/ld-linux-aarch64.so.1 -Wall -Werror -O2 \
    -I"$sdk/usr/include" -I"$tmp" "$sdk/usr/lib/Scrt1.o" \
    "$src/check.c" "$src/arch-main.c" "$sdk/usr/lib/libvulkan.so.1.4.370" \
    "$sdk/usr/lib/libc.so.6" "$sdk/usr/lib/ld-linux-aarch64.so.1" -o "$out"
