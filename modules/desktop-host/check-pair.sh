#!/usr/bin/env bash
# Read-only verification of the local pair and optionally one USB phone.
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
    ""|--usb) ;;
    *) echo "Usage: bash check-pair.sh [--usb]" >&2; exit 2 ;;
esac
identity=
for entry in desktop:out/TiroDesktop.apk triggermapper:../trigger-mapper/out/TriggerMapper.apk; do
    pkg=org.redmagicworkstation.${entry%%:*}
    apk=${entry#*:}
    cert=$(apksigner verify --print-certs "$apk" | awk '/^Signer #[0-9]+ certificate SHA-256 digest:/ {print $NF}')
    [[ $cert =~ ^[[:xdigit:]]{64}$ ]] || { echo "Expected a single signer for $pkg" >&2; exit 1; }
    [[ $cert == "${identity:-$cert}" ]] || { echo "Signing identities differ" >&2; exit 1; }
    identity=$cert
    if [[ ${1:-} == --usb ]]; then
        installed=$(adb -d shell "p=\$(pm path $pkg) && sha256sum \"\${p#package:}\"" | awk '{print $1}')
        [[ $installed == "$(sha256sum "$apk" | awk '{print $1}')" ]] || { echo "$pkg build mismatch" >&2; exit 1; }
    fi
done
echo "Matching APK signing identities"
if [[ ${1:-} == --usb ]]; then
    adb -d shell dumpsys package org.redmagicworkstation.triggermapper |
        grep -F 'org.redmagicworkstation.desktop.SLIDER: granted=true' >/dev/null
    echo "Installed builds match and the slider permission is granted"
fi
