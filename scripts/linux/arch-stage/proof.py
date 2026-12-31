"""Build a disposable offline verification test. Never install or extract the package."""
import argparse
import os
from base64 import b64encode
from pathlib import Path

from desktop_cache import reviewed
from stage import KEY, RING, digest, verify


def build(work, ring):
    item, = [row for row in reviewed((work / "plan").read_bytes()) if row[1] == "base"]
    if digest(ring) != RING:
        raise ValueError("Unexpected keyring")
    cache = work / "packages"
    verify(item, cache, ring.resolve(), True)
    package = cache / item[0]
    sig = cache / (item[0] + ".sig")
    return f"""#!/usr/bin/env bash
set -euo pipefail
umask 077
GNUPGHOME=$(mktemp -d /tmp/proof.XXXXXXXX)
export GNUPGHOME
test -d "$GNUPGHOME"
trap 'rm -r -- "$GNUPGHOME"' EXIT
cd "$GNUPGHOME"
gpg --no-options --batch --dearmor </usr/share/pacman/keyrings/archlinuxarm.gpg >ring.gpg
echo '{RING}  ring.gpg' | sha256sum -c -
echo '{b64encode(package.read_bytes()).decode()}' | base64 -d >sample
echo '{b64encode(sig.read_bytes()).decode()}' | base64 -d >sample.sig
echo '{item[4]}  sample' | sha256sum -c -
check() {{
    gpgv --keyring "$GNUPGHOME/ring.gpg" --status-fd 1 sample.sig sample >status 2>messages
}}
check
grep -qF '[GNUPG:] VALIDSIG {KEY} ' status
echo 'Expected signer confirmed'
cp sample original
cp sample.sig original.sig
printf x >>sample
if check; then echo 'Invalid sample accepted'; exit 1; fi
grep -qF '[GNUPG:] BADSIG ' status
echo 'Modified sample rejected'
{Path(__file__).with_name('transaction-check').read_text()}
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("ring", type=Path)
    args = parser.parse_args()
    script = build(args.work, args.ring)
    fd = os.open(args.work / "keyproof", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as out:
        out.write(script)
