#!/bin/bash
# Inside the slider-only Arch profile. Only accept idle-exit requests.
set -eu
fifo=/tmp/rm9s-mode
[[ -p $fifo ]] || exit 1
(
    # Preserve a local reader between requests. No request is evaluated as code.
    exec 3<> "$fifo"
    while IFS= read -r request <&3; do
        [[ $request == idle-exit ]] || continue
        # Recheck immediately before exit. Empty, invalid or missing replies fail closed.
        for pass in 1 2; do
            clients=$(timeout 3 hyprctl -i 0 -j clients 2>/dev/null) || continue 2
            [[ ${clients//[[:space:]]/} == '[]' ]] || continue 2
            if [[ $pass == 1 ]]; then sleep 0.12; fi
        done
        timeout 3 hyprctl -i 0 dispatch 'hl.dsp.exit()' || :
    done
) &
listener=$!
trap 'kill "$listener" 2>/dev/null || :; wait "$listener" 2>/dev/null || :' EXIT
"$@"
