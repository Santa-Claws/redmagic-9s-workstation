#!/usr/bin/env bash
# Simulate a guest without interacting with a phone or a real compositor.
set -euo pipefail
cd "$(dirname "$0")/.."
export LAB=$(mktemp -d)
trap 'rm -rf -- "$LAB"' EXIT
mkfifo "$LAB/request"
sed 's|^fifo=.*|fifo=$LAB/request|' scripts/slider/session.sh > "$LAB/session"
cat > "$LAB/hyprctl" <<'INNER'
#!/bin/bash
case "$*" in
  '-i 0 -j clients')
    case "$TEST" in
      idle) echo '[ ]' ;;
      busy) echo '[{"mapped":true}]' ;;
      invalid) echo 'invalid' ;;
      error) exit 1 ;;
      race) if test -f "$LAB/once"; then echo '[{}]'; else touch "$LAB/once"; echo '[]'; fi ;;
    esac ;;
  '-i 0 dispatch hl.dsp.exit()') echo exit >> "$LAB/result" ;;
  *) exit 1 ;;
esac
INNER
chmod +x "$LAB/hyprctl"
export PATH="$LAB:$PATH"
for TEST in busy error invalid race idle; do
    export TEST
    timeout 4 bash "$LAB/session" bash -c 'printf "ignore\nidle-exit\n" > "$LAB/request"; sleep 1'
    if [[ $TEST == idle ]]; then
        [[ $(cat "$LAB/result") == exit ]]
    else
        [[ ! -e "$LAB/result" ]]
    fi
done
echo "Idle, active, malformed, failed and changing client-list checks passed"
