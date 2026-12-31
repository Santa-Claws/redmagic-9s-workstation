#!/system/bin/sh
# Run from the Android shell inside Tiro Desktop, after the tirolab import.
set -euC
cd "$HOME"
src=config/profiles/slider.toml
dest=config/profiles/tirolab.toml
for dir in config config/profiles rootfs rootfs/tirolab rootfs/tirolab/root; do
    test -d "$dir" && test ! -L "$dir" || exit 1
done
test -f rootfs/tirolab/root/trialcheck
test -f "$src"
test ! -L "$src"
test ! -e "$dest"
test ! -L "$dest"
grep -Fxq 'id = "slider"' "$src"
grep -Fxq 'runtime = "proot"' "$src"
grep -Fxq "rootfs = \"$HOME/rootfs/trierarch-arch\"" "$src"
grep -Fq 'exec /bin/bash /root/rm9s-session.sh dbus-run-session -- start-hyprland ' "$src"
candidate=$(sed -e "s/^id = .*/id = \"tirolab\"/" -e "s/^name = .*/name = \"Tiro Lab\"/" -e "s@/rootfs/trierarch-arch@/rootfs/tirolab@g" -e "s@/bin/bash /root/rm9s-session.sh @@" config/profiles/slider.toml)
printf '%s\n' "$candidate" | grep -Fxq 'id = "tirolab"'
printf '%s\n' "$candidate" | grep -Fxq "rootfs = \"$HOME/rootfs/tirolab\""
if printf '%s\n' "$candidate" | grep -Eq 'rm9s-session|trierarch-arch|slider'; then
    exit 1
fi
printf '%s\n' "$candidate" > "$dest"
