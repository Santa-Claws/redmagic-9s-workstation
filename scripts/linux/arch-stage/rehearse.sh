#!/usr/bin/env bash
# Use only sandbox state. The optional candidate is an inert host archive.
set -euo pipefail
umask 077
[[ ( $# == 3 || $# == 4 ) && $EUID != 0 ]] || { echo 'Usage: rehearse.sh LOCAL KEYRING WORK [BASE.tar.gz]' >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
python3 -B "$here/stage.py" "$1" "$2" "$3"
localdb=$(realpath "$1")
ring=$(realpath "$2")
work=$(realpath "$3")
extra=()
if [[ $# == 4 ]]; then
    out=$(mktemp "$work/.candidate-XXXXXXXX")
    trap 'rm -f -- "$out"' EXIT
    extra=(--ro-bind "$(realpath "$4")" /base.gz --bind "$out" /export.gz)
fi
bwrap "${extra[@]}" --unshare-all --die-with-parent --new-session --clearenv \
    --setenv PATH /usr/bin --setenv HOME /tmp --setenv LC_ALL C \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib /lib64 \
    --uid 0 --gid 0 --dev /dev --proc /proc --tmpfs /tmp \
    --ro-bind "$localdb" /source --ro-bind "$ring" /ring \
    --ro-bind "$work/packages" /pkgs --ro-bind "$work/verified.sha256" /manifest \
    /bin/bash -eu -o pipefail <<'SANDBOX'
cd /pkgs
umask 022
sha256sum -c --quiet /manifest
mapfile -t files < <(awk '$2 !~ /[.]sig$/ {print "/pkgs/"$2}' /manifest)
mkdir -p /tmp/root /tmp/db /tmp/keys
chmod 700 /tmp/keys
options=(--dbonly --noscriptlet)
if [[ -f /base.gz ]]; then
    echo "84f17752d6d849e276ff316af0148ebce9062acdb24e768be781722d82250119  /manifest" | sha256sum -c -
    echo "42a4eeaa038994ffd31fa173256ef2f0ef511358eeb41b9ea1f8626391b9b319  /base.gz" | sha256sum -c -
    bsdtar -xf /base.gz -C /tmp/root --no-same-owner --no-acls --no-xattrs --no-fflags
    diff -qr /source /tmp/root/var/lib/pacman/local
    mv /tmp/root/var/lib/pacman/local /tmp/db/local
    mkdir /tmp/mask
    for hook in /tmp/root/usr/share/libalpm/hooks/*.hook /tmp/root/etc/pacman.d/hooks/*.hook; do
      [[ -f "$hook" ]] && ln -sf /dev/null "/tmp/mask/${hook##*/}"
    done
    for file in "${files[@]}"; do bsdtar -tf "$file"; done | awk -F/ '/[.]hook$/ { print $NF }' | sort -u | while read -r name; do ln -sf /dev/null "/tmp/mask/$name"; done
    mv /tmp/root/usr/bin/ldconfig /tmp/ldconfig.arm64
    options=(--hookdir /tmp/mask --noscriptlet)
else
    cp -r /source /tmp/db/local
fi
cp /ring /tmp/keys/pubring.gpg
echo '68B3537F39A313B3E574D06777193F152BDBE6A6:6:' | gpg --homedir /tmp/keys --import-ownertrust
cat >/tmp/config <<'CONF'
[options]
Architecture = aarch64
SigLevel = Required
LocalFileSigLevel = Required
GPGDir = /tmp/keys
DBPath = /tmp/db
LogFile = /tmp/log
CacheDir = /tmp
CONF
pac=(pacman --config /tmp/config --root /tmp/root --noconfirm)
"${pac[@]}" -Q > /tmp/original
awk '$1=="linux-aarch64" || $1 ~ /^linux-firmware(-|$)/ {print $1}' /tmp/original > /tmp/omit
mapfile -t omit < /tmp/omit
"${pac[@]}" -R "${options[@]}" "${omit[@]}" > /tmp/remove.log
"${pac[@]}" -U "${options[@]}" "${files[@]}" > /tmp/update.log
"${pac[@]}" -Dk
"${pac[@]}" -Q | wc -l
"${pac[@]}" -Q bash glibc pacman
if [[ -f /base.gz ]]; then
    cd /tmp/root
    [[ ! -e usr/bin/ldconfig ]]
    mv /tmp/ldconfig.arm64 usr/bin/ldconfig
    mv /tmp/db/local var/lib/pacman/local
    chmod 0700 usr/lib/dbus-daemon-launch-helper
    chmod u+rx var/lib/tpm2-tss/system/keystore
    find . -type f -perm /6000 -exec chmod a-s {} +
    find etc -name '*.pacnew' -print
    # Preserve only ordinary tar metadata. No capabilities, devices or host ACLs.
    [[ -z $(find . ! -type d ! -type l ! -type f -print -quit) ]]
    [[ -z $(find . -type f -perm /6000 -print -quit) ]]
    find . -mindepth 1 -maxdepth 1 -print0 | sort -z | tar --sort=name --numeric-owner \
        --owner=0 --group=0 --no-xattrs --no-acls --null -T - -cf - | gzip -1n > /export.gz
else
    mv /tmp/db/local /tmp/updated
fi
cp -r /source /tmp/db/local
"${pac[@]}" -Q > /tmp/restored
cmp /tmp/original /tmp/restored
echo "Original package inventory restored in temporary database"
SANDBOX
if [[ $# == 4 ]]; then
    gzip -t "$out"
    final="$work/candidate-$(sha256sum "$out" | cut -d' ' -f1).tar.gz"
    ln "$out" "$final"
    sha256sum "$final"
fi
