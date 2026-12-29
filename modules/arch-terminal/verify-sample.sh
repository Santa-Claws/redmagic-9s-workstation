#!/usr/bin/env bash
# Run as tiro from an online terminal. The mirror may retire this version.
set -eu
umask 077
[[ $(id -u) == 65532 && -n ${TIRO_CORE:-} ]]
d=$(mktemp -d "$HOME/.mirror-test.XXXXXXXX")
trap 'rm -rf -- "$d"' EXIT
cd "$d"
p=bash-5.3.20-1-aarch64.pkg.tar.xz
tiro-curl --max-filesize 2000000 -o "$p" "$TIRO_CORE/$p"
echo "e660aa3506d29ba0284c97467712ca6cbcf261bb5bc5917e14c96462aad186d6  $p" | sha256sum -c -
tiro-curl --max-filesize 16384 -o "$p.sig" "$TIRO_CORE/$p.sig"
export GNUPGHOME=$d
gpg --batch --dearmor < /usr/share/pacman/keyrings/archlinuxarm.gpg > keys.gpg
gpgv --status-fd 1 --keyring "$d/keys.gpg" "$p.sig" "$p" > result
grep -q '^\[GNUPG:\] VALIDSIG 68B3537F39A313B3E574D06777193F152BDBE6A6 ' result
echo 'Verified sample signature'
