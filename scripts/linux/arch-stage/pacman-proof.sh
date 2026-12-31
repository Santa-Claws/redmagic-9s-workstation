#!/usr/bin/env bash
# Validate local package policy entirely inside disposable Bubblewrap tmpfs.
set -euo pipefail
[[ $# == 2 && $EUID != 0 ]] || exit 2
ring=$(realpath "$1")
pkg=$(realpath "$2/base-3-4-any.pkg.tar.xz")
bwrap --unshare-all --new-session --die-with-parent --clearenv --uid 0 --gid 0 \
    --setenv HOME /tmp --setenv PATH /usr/bin --setenv LC_ALL C --tmpfs /tmp \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib /lib64 \
    --ro-bind "$(realpath "$(dirname "$0")/transaction-check")" /check --dev /dev --proc /proc --ro-bind "$ring" /ring --ro-bind "$pkg" /sample \
    --ro-bind "$pkg.sig" /signature bash -euo pipefail <<'SANDBOX'
cd "$(mktemp -d /tmp/proof.XXXXXXXX)"
echo '9403f923eed777ba0896a0b225e1522d3a7625234694c753ae26b27c29672aae  /ring
1eb64a67b93e1fb2a48dc4c25320bd26d55b7764fafac9de9f78515939cdbf4d  /sample' | sha256sum -c -
cp /sample original
cp /signature original.sig
cp /ring ring.gpg
source /check
SANDBOX
