#!/usr/bin/env bash
# Host only. Always use a new work directory, never a running guest.
set -euo pipefail
umask 077
[[ $# == 3 && $EUID != 0 ]] || { echo 'usage: desktop-lab.sh extract|plan|trial ARCHIVE WORK' >&2; exit 2; }
archive=$(realpath "$2")
work=$(realpath "$3")
here=$(cd "$(dirname "$0")" && pwd)
hash=bed33bc2dbe43d43b34b6ca21cc06412038186869b530ff60ab080fcde89348b
[[ -O $work && $(stat -c %a "$work") == 700 ]]
box=(bwrap --unshare-all --uid 0 --gid 0 --die-with-parent --new-session --clearenv
     --setenv PATH /usr/bin --setenv LC_ALL C --setenv HOME /tmp
     --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib /lib64
     --tmpfs /tmp --dev /dev --proc /proc)
if [[ $1 == extract ]]; then
    echo "$hash  $archive" | sha256sum -c -
    mkdir -m 700 "$work/image"
    "${box[@]}" --ro-bind "$archive" /input --bind "$work/image" /image \
        bash -euc 'bsdtar --strip-components 1 -xf /input -C /image --no-same-owner --no-acls --no-xattrs --no-fflags
        find /image -type f -perm /6000 -exec chmod a-s {} +
        test -d /image/var/lib/pacman/local'
    echo "$hash" >"$work/extracted"
    exit
fi
[[ $(cat "$work/extracted") == "$hash" && -d "$work/image" && ! -L "$work/image" ]]
box+=(--ro-bind "$work/image" /image --ro-bind "$work/sync" /sync)
if [[ $1 == plan ]]; then
    "${box[@]}" bash -euo pipefail <<'PLAN'
mkdir /tmp/db
cp -R /image/var/lib/pacman/local /tmp/db/
cp -R /sync /tmp/db/sync
test -z "$(find /tmp/db -type l -print -quit)"
cat >/tmp/config <<'CONF'
[options]
Architecture = aarch64
SigLevel = Required DatabaseOptional
DBPath = /tmp/db
CONF
for repo in core extra alarm aur; do
    test -s "/tmp/db/sync/$repo.db"
    printf '[%s]\nServer = https://mirror.math.princeton.edu/pub/archlinuxarm/aarch64/%s\n' "$repo" "$repo" >>/tmp/config
done
pac=(pacman --config /tmp/config)
"${pac[@]}" -Q | wc -l >&2
"${pac[@]}" -Dk >&2 || echo 'Inspect existing dependency errors' >&2
"${pac[@]}" -Sup --noconfirm --print-format '%r %n %v %s %h %l' cmake
PLAN
    exit
fi
[[ $1 == trial && -f ${RING:-} ]] || { echo 'trial requires RING' >&2; exit 2; }
tmp=$(mktemp -d "$work/.trial-XXXXXXXX")
trap 'rm -f "$tmp/candidate" "$tmp/plan" "$tmp/manifest"; rmdir "$tmp"' EXIT
bash "$0" plan "$archive" "$work" >"$tmp/plan"
python3 -B "$here/desktop_cache.py" "$tmp/plan" "$RING" "$work/packages" >"$tmp/manifest"
box+=(--ro-bind "$here/desktop_links.py" /links.py --ro-bind "$tmp/plan" /plan)
if [[ ${SMOKE:-0} == 1 ]]; then
    box+=(--setenv SMOKE 1)
fi
if [[ ${EXPORT:-0} == 1 ]]; then
    [[ ${SMOKE:-0} == 0 && ! -e $work/tirolab.tar.xz && ! -L $work/tirolab.tar.xz ]]
    install -m 600 /dev/null "$tmp/candidate"
    box+=(--bind "$tmp/candidate" /export.xz --setenv EXPORT 1 --ro-bind "$here/trialcheck" /trialcheck)
fi
"${box[@]}" --ro-bind "$work/packages" /pkgs --ro-bind "$tmp/manifest" /manifest \
    --ro-bind "$(realpath "$RING")" /ring bash -euo pipefail <<'TRIAL'
cd /pkgs
umask 022
echo '474bc3af8342bf82642b5d44743f9c825df4a612e8fee9ba67c28a94d4c95a69  /manifest' | sha256sum -c -
sha256sum -c --quiet /manifest
mapfile -t files < <(awk '$2 !~ /[.]sig$/ { print "/pkgs/"$2 }' /manifest)
mkdir /tmp/db /tmp/keys /tmp/mask
chmod 700 /tmp/keys
cp -R /image /tmp/root
mv /tmp/root/var/lib/pacman/local /tmp/db/local
bsdtar -tf /pkgs/cmake-4.5.2-1-aarch64.pkg.tar.xz >/tmp/cmake.files
python3 -IB /links.py
for hook in /tmp/root/usr/share/libalpm/hooks/*.hook /tmp/root/etc/pacman.d/hooks/*.hook; do
    [[ -f "$hook" ]] && ln -sf /dev/null "/tmp/mask/${hook##*/}"
done
printf "%s\0" "${files[@]}" | xargs -0 -P4 -n1 bash -euo pipefail -c '
    bsdtar -tf "$1" | sed -n "/[.]hook$/p" >"/tmp/${1##*/}.hooks"
' _
awk -F/ '/[.]hook$/ {print $NF}' /tmp/*.hooks | sort -u |
    while IFS= read -r name; do ln -sf /dev/null "/tmp/mask/$name"; done
mv /tmp/root/usr/bin/ldconfig /tmp/ldconfig.arm64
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
"${pac[@]}" -U --hookdir /tmp/mask --noscriptlet "${files[@]}" > /tmp/update.log
test ! -e /tmp/root/usr/bin/ldconfig
mv /tmp/ldconfig.arm64 /tmp/root/usr/bin/ldconfig
"${pac[@]}" -Dk
"${pac[@]}" -Q | wc -l
"${pac[@]}" -Q cmake hyprland aquamarine firefox
find /tmp/root/etc -name '*.pacnew' -print
test -z "$(find /tmp/root/usr -type l -lname '/data/*' -print -quit)"
awk '{print $2, $3}' /plan | sort > /tmp/expected
mapfile -t names < <(cut -d' ' -f1 /tmp/expected)
"${pac[@]}" -Q "${names[@]}" | sort | diff -u /tmp/expected -
if ! "${pac[@]}" -Qk "${names[@]}" > /tmp/presence 2>/tmp/missing; then
    head -20 /tmp/missing >&2
    grep -v ', 0 missing files$' /tmp/presence >&2 || true
    exit 1
fi
echo "Package versions and file checks passed for ${#names[@]} packages"
"${pac[@]}" -Qk cmake hyprland aquamarine firefox
if [[ ${SMOKE:-0} == 1 ]]; then
    cd /tmp/root
    ulimit -c 0
    arm=(timeout 15 qemu-aarch64 -L /tmp/root)
    loader=(usr/lib/ld-linux-aarch64.so.1 --list)
    mesa=opt/trierarch/gpu/mesa-26.0/usr/lib/aarch64-linux-gnu
    shim=opt/trierarch/compat/libaquamarine-compat.so
    for obj in usr/bin/Hyprland "$mesa"/{libEGL_mesa.so.0,libvulkan_freedreno.so,dri/zink_dri.so}; do
        "${arm[@]}" "${loader[@]}" --library-path "$mesa" --preload "$shim" "$obj" >/tmp/list
        grep -F "$shim" /tmp/list
        if [[ $obj == usr/bin/Hyprland ]]; then
            grep -F 'libaquamarine.so.15 =>' /tmp/list
            grep -F 'libdisplay-info.so.4 =>' /tmp/list
        fi
        echo "$obj resolved $(wc -l < /tmp/list) entries with Mesa and preload"
    done
    # Negative control using the unused prior copy, outside the launcher path.
    patch=opt/trierarch/compat/aquamarine
    if "${arm[@]}" "${loader[@]}" "$patch/libaquamarine.so.15" >/tmp/unpatched 2>&1; then
        echo 'Expected an unresolved library. Review the compatibility test.' >&2
        exit 1
    fi
    grep -F 'libdisplay-info.so.3: cannot open shared object file' /tmp/unpatched
    mkdir /tmp/compat
    cp /image/usr/lib/libdisplay-info.so.0.3.0 /tmp/compat/libdisplay-info.so.3
    echo 'c0c314ecf1e018e0f7feb3647934ffe2d266cd9a99e4978ecb75b452d7326c48  /tmp/compat/libdisplay-info.so.3' | sha256sum -c -
    "${arm[@]}" "${loader[@]}" --library-path "$patch:/tmp/compat" usr/bin/Hyprland >/tmp/desktop
    grep -F "libaquamarine.so.15 => $patch/" /tmp/desktop
    grep -F 'libdisplay-info.so.3 => /tmp/compat/' /tmp/desktop
    for obj in usr/bin/{Hyprland,kitty,cmake} opt/trierarch/compat/{aquamarine/libaquamarine.so.0.16.0,libtrierarch-udev-compat.so}; do
        "${arm[@]}" "${loader[@]}" --library-path /tmp/compat "$obj" >/tmp/list
        echo "$obj loaded $(wc -l < /tmp/list) entries"
    done
    for cmd in cmake ctest gcc g++; do
        "${arm[@]}" "usr/bin/$cmd" --version
    done
    cat >/tmp/demo.c <<'C'
extern int puts(const char *);
int main(void) { return puts("Tiro ARM64 toolchain passed") < 0; }
C
    "${arm[@]}" usr/lib/gcc/aarch64-unknown-linux-gnu/16.1.1/cc1 -quiet -O2 /tmp/demo.c -o /tmp/demo.s
    "${arm[@]}" usr/bin/as /tmp/demo.s -o /tmp/demo.o
    "${arm[@]}" usr/bin/ld -dynamic-linker /lib/ld-linux-aarch64.so.1 \
        usr/lib/crt1.o usr/lib/crti.o /tmp/demo.o usr/lib/libc.so.6 usr/lib/crtn.o \
        -rpath-link usr/lib -o /tmp/demo
    "${arm[@]}" /tmp/demo | grep -Fx 'Tiro ARM64 toolchain passed'
fi
if [[ ${EXPORT:-0} == 1 ]]; then
    cd /tmp/root
    mv root /tmp/upstream-root
    mv home /tmp/upstream-home
    mkdir -p root/.config home/beauty/Pictures/wallpaper
    cp /tmp/upstream-home/beauty/Pictures/wallpaper/luca-micheli.jpg home/beauty/Pictures/wallpaper/
    cp -R /tmp/upstream-root/.config/{hypr,kitty,noctalia,wofi} root/.config/
    mv etc/profile.d/99-trierarch-firefox.sh /tmp/
    mv etc/pacman.d/gnupg /tmp/upstream-keys
    mkdir -m 700 etc/pacman.d/gnupg
    sed -i 's/^LocalFileSigLevel .*/LocalFileSigLevel = Required/' etc/pacman.conf
    cp /trialcheck root/trialcheck
    "${pac[@]}" -Q | sort | sha256sum | tee root/inventory.sha256
    mv /tmp/db/local var/lib/pacman/local
    mv var/lib/pacman/sync /tmp/old-sync
    cp -R /sync var/lib/pacman/sync
    find . -type f -perm /6000 -exec chmod a-s {} +
    # The packaged D-Bus helper can have execute-only owner mode in a user namespace.
    chmod u+r usr/lib/dbus-daemon-launch-helper
    test -z "$(find . -type f ! -readable -print -quit)"
    test -z "$(find . -type l -lname '/data/*' -print -quit)"
    test -z "$(find . ! -type f ! -type d ! -type l -print -quit)"
    cd /tmp
    mv root arch
    tar --format=gnu --numeric-owner --owner=0 --group=0 --sort=name --hard-dereference -cf - arch |
        xz -T8 -0 >/export.xz
fi
TRIAL
if [[ ${EXPORT:-0} == 1 ]]; then
    ln -T "$tmp/candidate" "$work/tirolab.tar.xz"
    sha256sum "$work/tirolab.tar.xz"
fi
