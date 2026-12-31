#!/usr/bin/env bash
# Build a test APK with a disposable self-signed key. No ADB actions.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
: "${ANDROID_JAR:?Set ANDROID_JAR to the absolute path of API 36 android.jar}"
mkdir -p out
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir "$tmp/classes"
javac --release 11 -d "$tmp/tests" ../trigger-input/Shoulder{,Test}.java
java -ea -cp "$tmp/tests" org.redmagicworkstation.input.ShoulderTest
javac --release 11 -d "$tmp/tests" TargetPosition.java Bindings.java BindingsTest.java Slider.java SliderTest.java
java -ea -cp "$tmp/tests" org.redmagicworkstation.triggermapper.BindingsTest
java -ea -cp "$tmp/tests" org.redmagicworkstation.triggermapper.SliderTest
aapt2 compile --dir res -o "$tmp/res.zip"
aapt2 link -I "$ANDROID_JAR" --manifest AndroidManifest.xml "$tmp/res.zip" -o "$tmp/app.apk"
javac --release 11 -classpath "$ANDROID_JAR" -d "$tmp/classes" ../trigger-input/Shoulder.java Slider.java Mapper.java MappingService.java Profile.java TargetPosition.java Bindings.java
d8 --min-api 31 --lib "$ANDROID_JAR" --output "$tmp" "$tmp"/classes/org/redmagicworkstation/input/Shoulder.class "$tmp"/classes/org/redmagicworkstation/triggermapper/*.class
(cd "$tmp" && zip -q app.apk classes.dex)
zipalign -f 4 "$tmp/app.apk" "$tmp/aligned.apk"
if [[ -n ${MAPPER_KEYSTORE:-} ]]; then
    : "${MAPPER_PASSWORD_FILE:?Provide a private password file}"
    signing=(--ks "$MAPPER_KEYSTORE" --ks-pass "file:$MAPPER_PASSWORD_FILE")
else
    keytool -genkeypair -alias lab -keyalg RSA -keysize 3072 -validity 365 \
        -keystore "$tmp/lab.p12" -storepass disposable -dname 'CN=Trigger Mapper Lab'
    signing=(--ks "$tmp/lab.p12" --ks-pass pass:disposable)
fi
apksigner sign "${signing[@]}" --out "$tmp/test.apk" "$tmp/aligned.apk"
apksigner verify "$tmp/test.apk"
aapt2 dump permissions "$tmp/test.apk" > "$tmp/permissions"
[[ $(grep "uses-permission" "$tmp/permissions") == "uses-permission: name='org.redmagicworkstation.desktop.SLIDER'" ]]
cp "$tmp/test.apk" out/TriggerMapper.apk
