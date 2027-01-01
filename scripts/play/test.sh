#!/usr/bin/env bash
# Offline regression checks. Usage: test.sh LINEAGE STAGE
set -euo pipefail
here=$(dirname "$(realpath "${BASH_SOURCE[0]}")")
scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
"$here/stage.py" "$1" "$scratch/ok" --cache "$2/inputs"
"$here/probe.sh" "$1" "$scratch/ok"
echo corrupt >> "$scratch/ok/inputs/default.xml"
if "$here/stage.py" "$1" "$scratch/bad" --cache "$scratch/ok/inputs" 2>"$scratch/error"; then
    exit 1
fi
grep -q 'Checksum failed: default.xml' "$scratch/error"
[[ ! -e $scratch/bad ]]
echo 'Rejected corrupted cache'
