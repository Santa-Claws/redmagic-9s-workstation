#!/usr/bin/env bash
# Build only. Supply a separate app signing identity outside the repository.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
: "${ANDROID_JAR:?Set the absolute path to API 36 android.jar}"
: "${ARCH_KEYSTORE:?Set the absolute path to your app keystore}"
: "${ARCH_PASSWORD_FILE:?Set the private password file path}"
mkdir -p out
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/classes" "$tmp/lib/arm64-v8a"
export GOARCH=arm64 GOOS=linux CGO_ENABLED=0 GOPROXY=off
javac --release 11 -d "$tmp/tests" PlainOutput.java PlainOutputTest.java DragQueue.java DragQueueTest.java
java -ea -cp "$tmp/tests" org.redmagicworkstation.archterminal.PlainOutputTest
java -ea -cp "$tmp/tests" org.redmagicworkstation.archterminal.DragQueueTest
cp launcher.go verify-sample.sh "$tmp/"
enabled=false
if [[ -n ${TIRO_GPU_DIR:-} ]]; then
    ../../benchmarks/vulkan/arch-build.sh "$TIRO_GPU_DIR/sdk" "$tmp/compute"
    python3 -B pack-probe.py "$TIRO_GPU_DIR" "$tmp/gpu.tar.gz"
    cp gpu.go "$tmp/probe.go"
    enabled=true
else
    cp no-gpu.go "$tmp/probe.go"
fi
wayland=false
if [[ -n ${TIRO_WAYLAND_DIR:-} ]]; then
    bash wayland/build.sh "$TIRO_WAYLAND_DIR" "$tmp"
    cp wayland/session.go "$tmp/display.go"
    wayland=true
else
    cp wayland/disabled.go "$tmp/display.go"
fi
weston=false
if [[ -f "$tmp/weston-simple-shm" ]]; then weston=true; fi
scene=false
if [[ -f "$tmp/landscape" ]]; then scene=true; fi
echo "package org.redmagicworkstation.archterminal; final class Options { static final boolean GPU=$enabled, WAYLAND=$wayland, SCENE=$scene, WESTON=$weston; }" > "$tmp/Options.java"
go vet "$tmp/launcher.go" "$tmp/probe.go" "$tmp/display.go"
go build -trimpath -ldflags="-s -w" -o "$tmp/lib/arm64-v8a/libtiro.so" "$tmp/launcher.go" "$tmp/probe.go" "$tmp/display.go"
aapt2 compile --dir res -o "$tmp/res.zip"
aapt2 link -I "$ANDROID_JAR" --manifest AndroidManifest.xml "$tmp/res.zip" -o "$tmp/app.apk"
javac --release 11 -classpath "$ANDROID_JAR" -d "$tmp/classes" Terminal.java WaylandActivity.java DragQueue.java PlainOutput.java "$tmp/Options.java"
d8 --min-api 31 --lib "$ANDROID_JAR" --output "$tmp" "$tmp"/classes/org/redmagicworkstation/archterminal/*.class
(cd "$tmp" && zip -q app.apk classes.dex lib/arm64-v8a/libtiro.so)
zipalign -f -P 16 4 "$tmp/app.apk" "$tmp/aligned.apk"
apksigner sign --ks "$ARCH_KEYSTORE" --ks-pass "file:$ARCH_PASSWORD_FILE" \
    --out "$tmp/test.apk" "$tmp/aligned.apk"
apksigner verify "$tmp/test.apk"
aapt2 dump permissions "$tmp/test.apk" > "$tmp/permissions"
[[ $(grep 'uses-permission' "$tmp/permissions") == "uses-permission: name='android.permission.INTERNET'" ]]
cp "$tmp/test.apk" out/TiroArch.apk
