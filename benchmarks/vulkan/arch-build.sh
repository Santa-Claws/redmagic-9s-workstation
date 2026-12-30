#!/usr/bin/env bash
set -euo pipefail
src=$(realpath "$(dirname "$0")")
sdk=$(realpath "$1")
out=$(realpath "$2")
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
glslc -mfmt=c "$src/verify.comp" -o "$tmp/words.inc"
printf 'static const uint32_t shader[] =\n#include "words.inc"\n;\n' > "$tmp/shader.h"
glslc -mfmt=c "$src/transform.comp" -o "$tmp/transform.inc"
clang --target=aarch64-linux-gnu -ffreestanding -nostdlib -fuse-ld=lld -fPIE -pie \
    -Wl,--dynamic-linker=/lib/ld-linux-aarch64.so.1 -Wall -Werror -O2 \
    -I"$sdk/usr/include" -I"$tmp" "$sdk/usr/lib/Scrt1.o" \
    "$src/check.c" "$src/arch-main.c" "$src/offscreen.c" "$sdk/usr/lib/libvulkan.so.1.4.370" \
    "$sdk/usr/lib/libc.so.6" "$sdk/usr/lib/ld-linux-aarch64.so.1" -o "$out"
if [[ ${TIRO_EGL:-} == 1 ]]; then
    python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))' < "$src/preview.frag" > "$tmp/preview.inc"
    clang --target=aarch64-linux-gnu -ffreestanding -nostdlib -fuse-ld=lld -fPIE -pie \
        -Wl,--dynamic-linker=/lib/ld-linux-aarch64.so.1 -Wall -Werror -O2 \
        -I"$sdk/usr/include" -I"$tmp" "$sdk/usr/lib/Scrt1.o" "$src/egl-test.c" \
        "$sdk/usr/lib/libEGL.so.1.1.0" "$sdk/usr/lib/libGLESv2.so.2.1.0" \
        "$sdk/usr/lib/libc.so.6" "$sdk/usr/lib/ld-linux-aarch64.so.1" -o "$(dirname "$out")/egl-test"
fi
