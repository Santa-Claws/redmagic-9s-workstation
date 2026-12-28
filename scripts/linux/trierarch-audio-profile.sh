#!/system/bin/sh
# Run inside Trierarch's internal terminal, from its files directory.
set -eu
cd "$HOME"
f=config/profiles/trierarch-arch-proot-hyprland.toml
test -s "$f"
grep -q '^runtime = "proot"' "$f"
if grep -q '^\[audio\]' "$f"; then echo "Review existing audio configuration"; exit 1; fi
(set -C; { sed -e 's/^id = .*/id = "rm9s"/' -e 's/^name = .*/name = "RedMagic Arch"/' "$f"; printf '\n[audio]\nbackend = "pipewire"\n'; } > config/profiles/rm9s.toml) && trierarch status rm9s
