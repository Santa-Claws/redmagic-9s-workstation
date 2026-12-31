#!/usr/bin/env bash
# Local-only integration of the pinned GPL Trierarch 0.6.1 release with Tiro controls.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
: "${TRIERARCH_APK:?}" "${ANDROID_JAR:?}" "${MAPPER_KEYSTORE:?}" "${MAPPER_PASSWORD_FILE:?}"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p out "$tmp/classes"
echo "d9a244b7f74c3eece8e03b54762fe6616337f10daf344c3fef8adf045e6cd6a1  $TRIERARCH_APK" | sha256sum -c -
apksigner verify --print-certs "$TRIERARCH_APK" | grep -F 'certificate SHA-256 digest: e93fea7d99295c377285c845b80469886f2af591a110a20eb3e583dda7cca2e1'
# Preserve the IDs of the two resources referenced by the release manifest.
mkdir "$tmp/values"
echo '<resources><style name="DesktopTheme"/><item type="mipmap" name="desktop_icon">@android:drawable/sym_def_app_icon</item></resources>' > "$tmp/values/refs.xml"
printf '%s\n' 'org.redmagicworkstation.desktop:style/DesktopTheme = 0x7f100272' 'org.redmagicworkstation.desktop:mipmap/desktop_icon = 0x7f0d0000' > "$tmp/ids"
aapt2 compile "$tmp/values/refs.xml" -o "$tmp"
aapt2 link --stable-ids "$tmp/ids" "$tmp/values_refs.arsc.flat" -I "$ANDROID_JAR" --manifest AndroidManifest.xml -o "$tmp/manifest.apk"
javac --release 11 -classpath "$ANDROID_JAR" -d "$tmp/classes" *.java
d8 --min-api 31 --lib "$ANDROID_JAR" --output "$tmp" "$tmp"/classes/org/redmagicworkstation/desktop/*.class
python3 - "$tmp" "$TRIERARCH_APK" <<'PY'
from pathlib import Path
import sys, zipfile
d = Path(sys.argv[1])
with zipfile.ZipFile(sys.argv[2]) as src, zipfile.ZipFile(d/'manifest.apk') as manifest, zipfile.ZipFile(d/'local.apk','w') as out:
    for item in src.infolist():
        if item.filename.startswith(('lib/', 'res/', 'assets/', 'kotlin/', 'META-INF/services/', 'META-INF/androidx/')) or item.filename in ('classes.dex','resources.arsc'):
            out.writestr(item, src.read(item))
    out.writestr('AndroidManifest.xml',manifest.read('AndroidManifest.xml'))
    out.write(d/'classes.dex','classes2.dex')
    for name in ("health.sh","install.sh","session.sh"):
        out.write("../../scripts/slider/"+name,"assets/tiro/"+name)
    out.write("../../scripts/linux/trierarch-audio-profile.sh","assets/tiro/audio.sh")
PY
zipalign -f -P 16 4 "$tmp/local.apk" "$tmp/aligned.apk"
apksigner sign --ks "$MAPPER_KEYSTORE" --ks-pass "file:$MAPPER_PASSWORD_FILE" --out "$tmp/test.apk" "$tmp/aligned.apk"
apksigner verify "$tmp/test.apk"
python3 -B verify.py "$TRIERARCH_APK" "$tmp/test.apk"
aapt2 dump permissions "$tmp/test.apk" > "$tmp/permissions"
[[ $(grep "uses-permission" "$tmp/permissions") == "uses-permission: name='android.permission.INTERNET'" ]]
cp "$tmp/test.apk" out/TiroDesktop.apk
