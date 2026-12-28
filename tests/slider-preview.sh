#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
preview=scripts/diagnostics/slider-preview.py
# Observed stock ON/OFF pair, with duplicate and unrelated input inserted.
events=$'SW_PEN_INSERTED 00000001\nSW_PEN_INSERTED 00000001\nOTHER 00000000\nSW_PEN_INSERTED 00000002\nSW_PEN_INSERTED 00000000'
[[ $("$preview" --config <(printf '1 workstation\n0 android\n') <<< "$events") == $'Preview -> workstation\nPreview -> android' ]]
[[ $("$preview" --config <(printf '0 idle\n1 game\n') <<< "$events") == $'Preview -> game\nPreview -> idle' ]]
if "$preview" --config <(printf '1 game\n1 idle\n') </dev/null 2>/dev/null; then exit 1; fi
events=$'KEY_RED DOWN\nKEY_RED UP\nKEY_RED REPEAT\nKEY_GREEN DOWN\nKEY_GREEN UP'
[[ $("$preview" <<< "$events") == $'Preview -> workstation\nPreview -> android' ]]
echo 'Slider preview tests passed'
