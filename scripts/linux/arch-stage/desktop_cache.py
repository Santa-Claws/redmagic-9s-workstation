"""Verify the frozen desktop trial package set. Network access is opt-in."""
import argparse
import concurrent.futures
import hashlib
import os
from pathlib import Path
import sys

from stage import RING, digest, parse, verify

PLAN = '39769e887e6d24918eb9c167628ffcb826aa147ceed9fc427e76cd8eccd94e8c'


def reviewed(data):
    if hashlib.sha256(data).hexdigest() != PLAN:
        raise ValueError("Desktop plan changed. Review before accepting a new snapshot.")
    return [parse(row) for row in data.decode().splitlines()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('plan', 'ring', 'cache'):
        parser.add_argument(field, type=Path)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    items = reviewed(args.plan.read_bytes())
    ring = args.ring.resolve()
    if os.geteuid() == 0 or digest(ring) != RING or args.cache.is_symlink():
        raise SystemExit("Use an ordinary account, pinned keyring and private cache directory")
    args.cache.mkdir(mode=0o700, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        jobs = {pool.submit(verify, item, args.cache, ring, not args.fetch): item[0]
                for item in items}
        failed = 0
        for job in concurrent.futures.as_completed(jobs):
            if job.exception():
                print(jobs[job], job.exception(), file=sys.stderr)
                failed += 1
        if failed:
            raise SystemExit(f"{failed} packages failed verification")
        for job in jobs:
            sys.stdout.write(job.result())


if __name__ == '__main__':
    main()
