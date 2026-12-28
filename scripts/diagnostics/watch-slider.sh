#!/usr/bin/env bash
# Only watch the dedicated Nubia switch. Event numbering can change after reboot.
set -euo pipefail
node=$(adb -d shell getevent -lp | awk '/^add device / {node=$NF} /name: +"gpio-keys_nubia"/ {print node}' | tr -d "\r")
[[ "$node" =~ ^/dev/input/event[0-9]+$ ]] || { echo "No unique switch found"; exit 1; }
caps=$(adb -d shell getevent -lp "$node")
[[ "$caps" == *'"gpio-keys_nubia"'* && ( "$caps" == *SW_PEN_INSERTED* || ( "$caps" == *KEY_RED* && "$caps" == *KEY_GREEN* ) ) ]] || exit 1
echo 'Move Game Space ON then OFF. Waiting up to 90 seconds.'
adb -d shell -tt timeout 90 getevent -lt "$node" | awk '
{gsub(/\r/,"")}
/EV_KEY +KEY_(RED|GREEN) +DOWN/ { print $(NF-1), $NF; fflush() }
/EV_SW +SW_PEN_INSERTED / { print "SW_PEN_INSERTED", $NF; fflush() }'
