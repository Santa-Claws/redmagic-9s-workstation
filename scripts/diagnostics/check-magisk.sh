#!/usr/bin/env bash
# Read-only checks for this project's tested LineageOS 23.2 / Magisk 31.1 profile.
# Does not request superuser privileges, log serials or enumerate apps.
set -euo pipefail
if [[ ${1:-} != a && ${1:-} != b ]] || (( $# != 1 )); then
    echo "Usage: $0 EXPECTED_SLOT (a or b)" >&2
    exit 2
fi
query() { timeout 10 adb -d shell "$@" | tr -d '\r'; }
check() {
    local expected=$1
    shift
    if [[ $(query "$@") != "$expected" ]]; then
        echo "Review required for $*" >&2
        exit 1
    fi
}
check NX769J getprop ro.product.device
check 1 getprop sys.boot_completed
check "_$1" getprop ro.boot.slot_suffix
check unlocked getprop ro.boot.vbmeta.device_state
check orange getprop ro.boot.verifiedbootstate
check enforcing getprop ro.boot.veritymode
check encrypted getprop ro.crypto.state
check file getprop ro.crypto.type
check Enforcing getenforce
check 2000 id -u
check 31100 magisk -V
if ! query ps -A -o UID,NAME | awk '$1 == "0" && $2 == "magiskd" {found=1} END {exit !found}'; then
    echo "Could not confirm magiskd running as UID 0" >&2
    exit 1
fi
echo "Slot $1 booted. Magisk 31100 daemon UID 0, ADB UID 2000, encrypted, SELinux and verity enforcing."
