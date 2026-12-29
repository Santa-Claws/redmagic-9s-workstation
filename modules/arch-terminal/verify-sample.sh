#!/usr/bin/env bash
# Run as tiro with the fixed package and signature on stdin. The mirror may retire this version.
set -eu
umask 077
[[ $(id -u) == 65532 ]]
d=$(mktemp -d "$HOME/.mirror-test.XXXXXXXX")
trap 'rm -rf -- "$d"' EXIT
cd "$d"
p=bash-5.3.20-1-aarch64.pkg.tar.xz
dd iflag=fullblock bs=1825508 count=1 status=none of="$p"
echo "e660aa3506d29ba0284c97467712ca6cbcf261bb5bc5917e14c96462aad186d6  $p" | sha256sum -c -
dd iflag=fullblock bs=566 count=1 status=none of="$p.sig"
echo "6e7462b2e4f5c70a33221e21f152b026f38dd1e2a73fbcac30da852c71a7688d  $p.sig" | sha256sum -c -
export GNUPGHOME=$d
gpg --batch --dearmor < /usr/share/pacman/keyrings/archlinuxarm.gpg > keys.gpg
gpgv --status-fd 1 --keyring "$d/keys.gpg" "$p.sig" "$p" > result
grep -q '^\[GNUPG:\] VALIDSIG 68B3537F39A313B3E574D06777193F152BDBE6A6 ' result
echo 'Verified sample signature'
