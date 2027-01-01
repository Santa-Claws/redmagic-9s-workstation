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
prefix="$PWD/../../scripts/privacy/route-prefix-check"
bash "$prefix/test.sh"
javac --release 11 -classpath "$ANDROID_JAR" -d "$tmp/tests" Coverage.java CoverageTest.java Peer.java PeerTest.java Session.java SessionTest.java SessionStatus.java SessionStatusTest.java
java -cp "$tmp/tests" org.redmagicworkstation.routecheck.CoverageTest
java -cp "$tmp/tests" org.redmagicworkstation.routecheck.PeerTest
java -cp "$tmp/tests" org.redmagicworkstation.routecheck.SessionStatusTest
python3 -B session_test.py "$tmp/tests"
aapt2 link -I "$ANDROID_JAR" --manifest AndroidManifest.xml -o "$tmp/app.apk"
javac --release 11 -classpath "$ANDROID_JAR" -d "$tmp/classes" Check.java DefaultWatch.java Coverage.java Peer.java Session.java SessionStatus.java \
    "$prefix/Advertised.java" "$prefix/PrefixCheck.java"
d8 --min-api 29 --lib "$ANDROID_JAR" --output "$tmp" "$tmp"/classes/org/redmagicworkstation/routecheck/*.class
(cd "$tmp" && zip -q app.apk classes.dex)
zipalign -f 4 "$tmp/app.apk" "$tmp/aligned.apk"
keytool -genkeypair -alias lab -keyalg RSA -keysize 3072 -validity 365 \
    -keystore "$tmp/lab.p12" -storepass disposable -dname 'CN=Route Check Lab'
apksigner sign --ks "$tmp/lab.p12" --ks-pass pass:disposable \
    --out "$tmp/test.apk" "$tmp/aligned.apk"
apksigner verify "$tmp/test.apk"
aapt2 dump permissions "$tmp/test.apk" > "$tmp/permissions"
grep "uses-permission" "$tmp/permissions" | cut -d"'" -f2 | sort > "$tmp/actual"
diff -u <(printf "%s\n" android.permission.ACCESS_NETWORK_STATE android.permission.INTERNET) "$tmp/actual"
cp "$tmp/test.apk" out/RouteCheck.apk
