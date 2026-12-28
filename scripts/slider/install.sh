#!/system/bin/sh
# From Trierarch files directory, with the verified scripts in rm9s-usb.
set -eu
cd "$HOME"
umask 077
src=config/profiles/rm9s.toml
dst=config/profiles/slider.toml
tree=rootfs/trierarch-arch
grep -q '^runtime = "proot"' "$src"
grep -q 'exec dbus-run-session' "$src"
test ! -e "$dst"
test ! -e "$tree/root/rm9s-session.sh"
test -p "$tree/tmp/rm9s-mode" || mkfifo "$tree/tmp/rm9s-mode"
set -C
cat rm9s-usb/session.sh > "$tree/root/rm9s-session.sh"
sed -e 's/^id = .*/id = "slider"/' -e 's/^name = .*/name = "RedMagic slider"/' \
    -e 's@exec dbus-run-session@exec /bin/bash /root/rm9s-session.sh dbus-run-session@' "$src" > "$dst"
