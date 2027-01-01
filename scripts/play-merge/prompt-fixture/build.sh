#!/usr/bin/env bash
# Offline host build. No ADB, platform keys, hidden APIs or device work.
set -euo pipefail
umask 077
[[ $# == 3 ]] || { echo "Usage: $0 FROZEN OUT NEW_DIRECTORY" >&2; exit 2; }
here=$(dirname "$(realpath "$0")")
root=$(realpath "$1")
tools=$(realpath "$2")/host/linux-x86/bin
dest=$(realpath -m "$3")
repo=$(realpath "$here/../../..")
[[ $dest != "$repo" && $dest != "$repo/"* ]] || { echo "Use an external directory" >&2; exit 2; }
mkdir -m 700 -- "$dest"
cd "$dest"
sdk=$root/prebuilts/sdk/36/public/android.jar
export JAVA_HOME=$root/prebuilts/jdk/jdk21/linux-x86
export PATH=$JAVA_HOME/bin:$PATH
kotlin=$root/external/kotlinc
python3 -I -B - "$here" <<'PY'
from pathlib import Path
import sys
here = Path(sys.argv[1])
source = (here.parent / 'Pending.kt.in').read_text()
start, end = '// BEGIN pure checks', '// END pure checks'
marker = '// INSERT PREDICATES FROM Pending.kt.in'
runner = (here / 'Runner.kt').read_text()
if source.count(start) != 1 or source.count(end) != 1 or runner.count(marker) != 1:
    raise ValueError('Unexpected fixture or policy layout')
policy = source.split(start)[1].split(end)[0]
if policy.count('privileged') != 2 or 'private fun validSession(' not in policy:
    raise ValueError('Recheck installer authority and session tests')
Path('Runner.kt').write_text(runner.replace(marker, policy.replace('privileged', 'authorityProxy')))
PY
"$kotlin/bin/kotlinc" -jvm-target 17 -cp "$sdk" -d runner.jar Runner.kt
"$tools/d8" --min-api 36 --lib "$sdk" --output . runner.jar "$kotlin/lib/kotlin-stdlib.jar"
"$tools/aapt2" link -I "$sdk" --manifest "$here/AndroidManifest.xml" \
    --min-sdk-version 36 --target-sdk-version 36 -o raw.apk
zip -q -X -0 raw.apk classes.dex
"$tools/zipalign" 4 raw.apk aligned.apk
trap 'rm -f -- "$dest/test.pk8"' EXIT
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -quiet |
    openssl pkcs8 -topk8 -nocrypt -outform DER -out test.pk8
openssl req -new -x509 -key test.pk8 -keyform DER -days 14 \
    -subj '/CN=Disposable Installer Probe' -out test.pem
"$tools/apksigner" sign --key test.pk8 --cert test.pem --v4-signing-enabled false \
    --out prompt.apk aligned.apk
"$tools/zipalign" -c 4 prompt.apk
"$tools/apksigner" verify --verbose --print-certs prompt.apk > verify.txt
"$tools/aapt2" dump xmltree prompt.apk --file AndroidManifest.xml > manifest.txt
if grep -Eq 'E: (uses-permission|permission|activity|service|provider|receiver)' manifest.txt; then
    echo 'Unexpected permissions or app components' >&2
    exit 1
fi
sha256sum prompt.apk | tee SHA256SUMS
