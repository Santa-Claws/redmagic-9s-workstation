#!/usr/bin/env bash
set -euo pipefail
umask 077
[[ $# == 6 ]] || { echo "Usage: $0 FROZEN OUT OVERLAY_TREE COMPILED_CLASSES CATALOG CACHE" >&2; exit 2; }
here=$(dirname "$(realpath "$0")")
orig=$(realpath "$1")
out=$(realpath "$2")
stage=$(realpath "$3")/packages/apps/GmsCompat
classes=$(realpath "$4")
catalog=$(realpath "$5")
cache=$(realpath "$6")
jdk=$orig/prebuilts/jdk/jdk25/linux-x86/bin
work=$(mktemp -d "$cache/verify.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
cd "$work"
python3 -IB "$here/check.py" "$catalog" "$cache" "$orig/prebuilts/sdk/tools/linux" "$jdk"
cp "$stage/src/app/grapheneos/gmscompat/GmsCompatConfigParser.java" .
cp "$stage/assets/gmscompat_config" 170
sha256sum --check --quiet <<'SUMS'
cd7b24689f8c2c98d2cfed1dc161464556f6a7507e490db8c476d22e446c56a7  GmsCompatConfigParser.java
e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244  170
SUMS
grep -q 'android:versionCode="1009"' "$stage/AndroidManifest.xml"
grep -qx 'ro.build.version.sdk=36' "$out/target/product/tiro/system/build.prop"
base=$out/soong/.intermediates
modules=$base/packages/modules
cp="$classes:$base/frameworks/base/framework-minus-apex/android_common/combined/framework.jar"
cp+=":$modules/Bluetooth/framework/framework-bluetooth.impl/android_common_apex36/combined/framework-bluetooth.jar"
cp+=":$modules/Nfc/framework/framework-nfc.impl/android_common_apex36/combined/framework-nfc.jar"
cp+=":$modules/Wifi/framework/framework-wifi.impl/android_common_apex31/combined/framework-wifi.jar"
cp+=":$modules/Permission/framework-s/framework-permission-s.impl/android_common_apex31/combined/framework-permission-s.jar"
"$jdk/javac" -proc:none -cp "$cp" -d . "$here"/../parser/*.java GmsCompatConfigParser.java "$here/Candidate.java"
for asset in 170 179; do "$jdk/java" -cp ".:$cp" PublicApi "$asset"; done
"$jdk/java" -cp "api:.:$cp" app.grapheneos.gmscompat.ParserTest 170
"$jdk/java" -cp "api:.:$cp" app.grapheneos.gmscompat.Candidate
