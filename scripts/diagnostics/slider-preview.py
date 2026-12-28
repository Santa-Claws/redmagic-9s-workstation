#!/usr/bin/env python3
"""Read watch-slider.sh output on stdin. Print mode changes without running actions."""
import argparse
from pathlib import Path
import sys


def transitions(lines, modes):
    previous = None
    for line in lines:
        fields = line.split()
        state = {('SW_PEN_INSERTED', '00000000'): 0,
                 ('SW_PEN_INSERTED', '00000001'): 1,
                 ('KEY_RED', 'DOWN'): 1,
                 ('KEY_GREEN', 'DOWN'): 0}.get(tuple(fields))
        if state is None:
            continue
        mode = modes[state]
        if mode != previous:
            yield mode
            previous = mode


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    default = Path(__file__).resolve().parents[2] / 'configs/hardware/slider.conf'
    parser.add_argument('--config', type=Path, default=default)
    args = parser.parse_args()
    mapping = {}
    for line in args.config.read_text().splitlines():
        parts = line.partition('#')[0].split()
        if not parts:
            continue
        if len(parts) != 2 or parts[0] not in ('0', '1') or int(parts[0]) in mapping:
            parser.error('Expected one mapping per switch value (0 or 1)')
        mapping[int(parts[0])] = parts[1]
    if len(mapping) != 2:
        parser.error('Both switch values must be configured')
    for target in transitions(sys.stdin, mapping):
        print('Preview ->', target, flush=True)
