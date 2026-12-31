#!/system/bin/sh
# Run from Tiro Desktop's internal Android shell after slider is stopped.
set -eu
umask 077
cd "${TIRO_TEST_TREE:-$HOME/rootfs/trierarch-arch/root}"
n=.local/state/noctalia/settings.toml
k=.config/kitty/kitty.conf
b=.config/tiro-mobile-v2
for f in "$n" "$k"; do
    test -f "$f" && test ! -L "$f" || exit 1
done
replace() {
    (set -C; cat "$1" > "$2.tiro-new")
    mv "$2.tiro-new" "$2"
}
# Resizing for Android IME can introduce subpixel rounding and a final newline change.
normalized() {
    awk '
    /^[[:space:]]*\[/ { widget=0 }
    /^[[:space:]]*\[(desktop|lockscreen)_widgets\.widget\.[a-z_]+_main\]$/ { widget=1 }
    widget && ($1=="cx" || $1=="cy") && $3 ~ /^[0-9]+[.][0-9]+$/ {
        sub(/= [0-9.]+$/, sprintf("= %.3f",$3))
    }
    { print }
    ' "$1"
}
case ${1:-} in
apply)
    grep -qx 'font_size 13\.0' "$k"
    test ! -e "$b" && test ! -L "$b" || exit 1
    work=$(mktemp -d .config/tiro-stage.XXXXXXXX)
    trap 'rm -f "$work/noctalia.mobile" "$work/kitty.mobile" "$work/noctalia.orig" "$work/kitty.orig"; rmdir "$work"' EXIT
    cp "$n" "$work/noctalia.orig"
    cp "$k" "$work/kitty.orig"
    awk '
    /^[[:space:]]*\[/ { w=0 }
    /^[[:space:]]*\[desktop_widgets\.widget\.clock_main\]$/ { w=1 }
    /^[[:space:]]*\[desktop_widgets\.widget\.calendar_main\]$/ { w=2 }
    w && $1=="placement_width" && $3==558 { width[w]++ }
    w && $1=="placement_height" && $3==1240 { height[w]++ }
    w && $1=="cx" { sub(/= .*/, "= 279.0"); x[w]++ }
    w && $1=="cy" { sub(/= .*/, w==1 ? "= 224.0" : "= 544.0"); y[w]++ }
    w==1 && ($1=="box_width" || $1=="box_height") { sub(/= .*/, "= 232.0") }
    { print }
    END { for(i=1;i<=2;i++) if(width[i]!=1 || height[i]!=1 || x[i]!=1 || y[i]!=1) exit 1 }
    ' "$n" > "$work/noctalia.mobile"
    sed 's/^font_size 13\.0$/font_size 15.0/' "$k" > "$work/kitty.mobile"
    grep -qx 'font_size 15\.0' "$work/kitty.mobile"
    cmp "$n" "$work/noctalia.orig" && cmp "$k" "$work/kitty.orig" || exit 1
    mv "$work" "$b"
    trap - EXIT
    replace "$b/noctalia.mobile" "$n"
    replace "$b/kitty.mobile" "$k"
    ;;
check|restore)
    normalized "$n" > "$b/current.check"
    normalized "$b/noctalia.mobile" > "$b/mobile.check"
    cmp "$b/current.check" "$b/mobile.check" && cmp "$k" "$b/kitty.mobile" || {
        echo 'Settings changed. Compare backups manually.'
        exit 1
    }
    if [ "$1" = check ]; then echo TIRO_MOBILE_MATCH; exit 0; fi
    replace "$b/noctalia.orig" "$n"
    replace "$b/kitty.orig" "$k"
    mv "$b" "$b.restored.$$"
    ;;
*) echo 'Use apply, check or restore'; exit 1 ;;
esac
echo "TIRO_MOBILE_OK $1"
