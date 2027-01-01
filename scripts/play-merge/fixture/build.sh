#!/usr/bin/env bash
# Host build only. Always use a fresh empty path outside the repository.
set -euo pipefail
umask 077
[[ $# == 3 ]] || { echo "Usage: $0 FROZEN OUT NEW_DIRECTORY" >&2; exit 2; }
here=$(dirname "$(realpath "$0")")
root=$(realpath "$1")
out=$(realpath "$2")
dest=$(realpath -m "$3")
repo=$(realpath "$here/../../..")
[[ $dest != "$repo" && $dest != "$repo/"* ]] || { echo "Use an external directory" >&2; exit 2; }
mkdir -m 700 -- "$dest"
cd "$dest"
tools=$out/host/linux-x86/bin
sdk=$root/prebuilts/sdk/36/public
android=$sdk/android.jar
export JAVA_HOME=$root/prebuilts/jdk/jdk21/linux-x86
export PATH=$JAVA_HOME/bin:$PATH
kotlin=$root/external/kotlinc
stdlib=$kotlin/lib/kotlin-stdlib.jar
prefix=org.redmagicworkstation.fixture
mkdir gen
"$tools/aidl" --lang=java --min_sdk_version 36 -I"$here" -p"$sdk/framework.aidl" -ogen \
    "$here"/org/redmagicworkstation/fixture/*.aidl
# Keep policy code identical except for package relocation and the fixture eligibility predicate.
sed -e "s/^package app\.grapheneos\.gmscompat$/package $prefix/" \
    -e '/^import android\.app\.compat\.gms\.GmsCompat$/d' \
    -e 's/GmsCompat\.isEnabledFor(/FixtureEligibility.isEnabledFor(/' "$here/../Role.kt.in" >Role.kt
grep -Fxq "package $prefix" Role.kt
grep -Fq 'FixtureEligibility.isEnabledFor(app, false)' Role.kt
"$kotlin/bin/kotlinc" -jvm-target 17 -cp "$android" -d policy Role.kt "$here/Eligibility.kt"
jar cf policy.jar -C policy .
for name in Gate Relay Runner; do
    id=${name,,}
    mkdir -p "$id/classes"
    javac -proc:none --release 17 -cp "$android:$stdlib:policy.jar" -d "$id/classes" \
        gen/org/redmagicworkstation/fixture/*.java "$here/Peers.java" "$here/$name.java"
    jar cf "$id/code.jar" -C "$id/classes" .
    deps=()
    if [[ $name == Gate ]]; then deps=(policy.jar "$stdlib"); fi
    "$tools/d8" --min-api 36 --lib "$android" --output "$id" "$id/code.jar" "${deps[@]}"
    {
        echo "<manifest xmlns:android=\"http://schemas.android.com/apk/res/android\" package=\"$prefix.$id\" android:versionCode=\"1\">"
        echo '<queries>'
        for other in gate runner relay; do
            if [[ $id != "$other" ]]; then echo "<package android:name=\"$prefix.$other\"/>"; fi
        done
        echo '</queries>'
        permission=$prefix.permission.BIND
        if [[ $name == Gate ]]; then
            echo "<permission android:name=\"$permission\" android:protectionLevel=\"signature\"/>"
        elif [[ $name == Runner ]]; then
            echo "<uses-permission android:name=\"$permission\"/>"
            echo "<instrumentation android:name=\"$prefix.Runner\" android:targetPackage=\"$prefix.runner\"/>"
        fi
        echo '<application android:allowBackup="false" android:testOnly="true">'
        if [[ $name != Runner ]]; then
            echo "<service android:name=\"$prefix.$name\" android:exported=\"true\" android:permission=\"$permission\"/>"
        fi
        echo '</application></manifest>'
    } >"$id/AndroidManifest.xml"
    "$tools/aapt2" link -I "$android" --manifest "$id/AndroidManifest.xml" \
        --min-sdk-version 36 --target-sdk-version 36 -o "$id/raw.apk"
    (cd "$id" && zip -q -X -0 raw.apk classes.dex)
    "$tools/zipalign" -f 4 "$id/raw.apk" "$id/aligned.apk"
done
# No platform keys. Remove this throwaway private key even when signing fails.
trap 'rm -f -- "$dest/fixture.pk8"' EXIT
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -quiet |
    openssl pkcs8 -topk8 -nocrypt -outform DER -out fixture.pk8
openssl req -new -x509 -key fixture.pk8 -keyform DER -days 14 \
    -subj '/CN=Disposable Binder Fixture' -out fixture.pem
for id in gate relay runner; do
    "$tools/apksigner" sign --key fixture.pk8 --cert fixture.pem --v4-signing-enabled false \
        --out "$id.apk" "$id/aligned.apk"
    "$tools/zipalign" -c 4 "$id.apk"
    "$tools/apksigner" verify --verbose --print-certs "$id.apk" >"$id/verify.txt"
    grep '^Signer #1 certificate SHA-256 digest:' "$id/verify.txt" >"$id/signer"
    if [[ $id != gate ]]; then cmp gate/signer "$id/signer"; fi
    "$tools/aapt2" dump xmltree "$id.apk" --file AndroidManifest.xml >"$id/manifest.txt"
done
sha256sum gate.apk relay.apk runner.apk >SHA256SUMS
echo "Signed and verified three test APKs in $dest"
