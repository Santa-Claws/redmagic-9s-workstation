#!/usr/bin/env python3
"""Use a single local Settings link in the pinned authority.py output."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from appconf import run_stage
from trim import check, digest
from wiring_settings import apply


def transform(frozen, before):
    check(digest(before) == "77cbb76cf316a687cbcaa6e865e4e4a7c0def163d25bd039b0c5947682600776",
          "expected reviewed authority.py output")
    return apply(frozen, before)


if __name__ == "__main__":
    run_stage(transform, __doc__)
