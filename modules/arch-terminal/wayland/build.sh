#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk=$1/wl-sdk/usr
out=$2
(cd "$sdk/lib" && sha256sum --check --quiet <<'HASHES'
ccae8b4a09ec07ce893cf276697bab766d7e406efe4c42e0149680c755b96437  libwayland-client.so.0.26.0
c02e55b3b3e852dd7fbf0478cd5cbfc7da276e697478cc0180b4b3795beff5c8  libwayland-server.so.0.26.0
HASHES
)
bash protocol.sh "$out"
for side in client server; do
    sources=("$side.c")
    if [[ $side == server ]]; then sources+=(shell.c "$out/xdg-shell-protocol.c"); fi
    clang --target=aarch64-linux-gnu --sysroot="$1/wl-sdk" -nostdlib -fuse-ld=lld -fPIE -pie \
      -Wl,--dynamic-linker=/lib/ld-linux-aarch64.so.1 -Wall -Werror -O2 \
      -I"$out" "$sdk/lib/Scrt1.o" "${sources[@]}" "$sdk/lib/libwayland-$side.so.0.26.0" \
      "$sdk/lib/libc.so.6" "$sdk/lib/ld-linux-aarch64.so.1" -o "$out/$side"
    cp "$sdk/lib/libwayland-$side.so.0.26.0" "$out/libwayland-$side.so.0"
done
extra=()
if [[ -f "$1/weston-simple-shm" ]]; then
    cp "$1/weston-simple-shm" "$out/weston-simple-shm"
    echo "eaa04c4e2e0a97e896d95e94492f9680d54b35e34a2e7d647949e04847269b30  $out/weston-simple-shm" | sha256sum -c -
    chmod 755 "$out/weston-simple-shm"
    extra+=(weston-simple-shm)
fi
if [[ -n ${TIRO_GPU_DIR:-} && ${TIRO_EGL:-} == 1 ]]; then
    egl=$TIRO_GPU_DIR/sdk/usr
    python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))' < scene.frag > "$out/scene.inc"
    clang --target=aarch64-linux-gnu --sysroot="$1/wl-sdk" -nostdlib -fuse-ld=lld -fPIE -pie \
      -Wl,--dynamic-linker=/lib/ld-linux-aarch64.so.1 -Wall -Werror -O2 -DUSE_GLES \
      -I"$egl/include" -I"$out" "$sdk/lib/Scrt1.o" client.c render.c "$sdk/lib/libwayland-client.so.0.26.0" \
      "$egl/lib/libEGL.so.1.1.0" "$egl/lib/libGLESv2.so.2.1.0" \
      "$sdk/lib/libc.so.6" "$sdk/lib/ld-linux-aarch64.so.1" -o "$out/landscape"
    extra+=(landscape)
fi
tar -C "$out" -czf "$out/wayland.tar.gz" client server libwayland-{client,server}.so.0 "${extra[@]}"
