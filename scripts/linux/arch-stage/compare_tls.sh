#!/usr/bin/env bash
# Compare a local export with the pinned Mozilla package using host p11-kit.
set -euo pipefail
umask 077
[[ $# == 2 && $EUID != 0 ]] || { echo 'usage: bash compare_tls.sh EXPORT MOZILLA_PACKAGE' >&2; exit 2; }
work=$(mktemp -d)
trap 'rm -r -- "$work"' EXIT
mkdir "$work/source" "$work/output"
pkg=$(realpath "$2")
expected=8306cd53fc9e07520ba905ee9cf66a51f33c4a59faed9212e5c2a202fdab976e
[[ $(sha256sum < "$pkg" | cut -d' ' -f1) == "$expected" ]]
tar -xOJf "$pkg" usr/share/ca-certificates/trust-source/mozilla.trust.p11-kit > "$work/source/mozilla.trust.p11-kit"
tar -xOJf "$1" arch/etc/ca-certificates/extracted/tls-ca-bundle.pem > "$work/guest.pem"
bwrap --unshare-all --die-with-parent --new-session --clearenv --setenv PATH /usr/bin --setenv HOME /tmp \
    --ro-bind /usr /usr --symlink usr/lib /lib64 --symlink usr/lib /lib --dev /dev --tmpfs /tmp \
    --ro-bind "$work/source" /usr/share/ca-certificates/trust-source --dir /etc/ca-certificates/trust-source \
    --bind "$work/output" /out trust extract --comment --format=pem-bundle --filter=ca-anchors \
    --purpose=server-auth /out/reference.pem
python - "$work" <<'PY'
from pathlib import Path
import ssl
import sys


def anchors(path):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cafile=path)
    certs = set(ctx.get_ca_certs(binary_form=True))
    if not certs or len(certs) != path.read_bytes().count(b"-----BEGIN CERTIFICATE-----"):
        raise ValueError("Incomplete or duplicate CA set")
    return certs


root = Path(sys.argv[1])
guest = anchors(root / "guest.pem")
reference = anchors(root / "output/reference.pem")
print("Guest", len(guest), "extra", len(guest-reference), "missing", len(reference-guest))
sys.exit(guest != reference)
PY
