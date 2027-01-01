#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
javac --release 11 -proc:none -d "$tmp" PrefixCheck.java PrefixCheckTest.java
java -Xmx64m -cp "$tmp" org.redmagicworkstation.routecheck.PrefixCheckTest
if [[ -n ${ANDROID_JAR:-} ]]; then
    javac --release 11 -proc:none -classpath "$ANDROID_JAR" -d "$tmp" PrefixCheck.java Advertised.java
    echo "PASS adapter compile"
fi
