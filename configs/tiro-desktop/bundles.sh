#!/system/bin/sh
# Run from Tiro Desktop's Android shell with the guest stopped.
set -eu
cd "$HOME"
case ${1-} in
    tools) names="fish nvim toolscheck" ;;
    build) names="node cmake ctest buildcheck" ;;
    npm) names="npm npx npmcheck" ;;
    *) exit 2 ;;
esac
root=rootfs/trierarch-arch
dir=opt/tiro-$1
bin=$root/usr/local/bin
dest=$root/$dir
archive=$1.tar
absent() { test ! -e "$1" && test ! -L "$1"; }
for p in rootfs "$root" "$root/opt" "$root/usr" "$root/usr/local" "$bin"; do
    test -d "$p"
    test ! -L "$p"
done
target() {
    case "$1" in
        fish|npm|npx) echo "../../../$dir/usr/bin/$1" ;;
        *) echo "../../../$dir/$1" ;;
    esac
}
case ${2-} in
    apply)
        test "${#3}" = 64
        case "$3" in *[!0-9a-f]*) exit 2 ;; esac
        test -f "$archive"
        test ! -L "$archive"
        echo "$3  $archive" | sha256sum -c -
        absent "$dest"
        for n in $names; do absent "$bin/$n"; done
        mkdir "$dest"
        # Android Toybox fails to create the nested gyp tree implicitly.
        if test "$1" = npm; then
            mkdir -p "$dest/usr/lib/node_modules/node-gyp/gyp/pylib/gyp/generator"
        fi
        tar -xf "$archive" -C "$dest"
        for n in $names; do test -x "$bin/$(target "$n")"; done
        for n in $names; do ln -s "$(target "$n")" "$bin/$n"; done ;;
    check|restore) ;;
    *) exit 2 ;;
esac
test ! -L "$dest"
for n in $names; do
    test "$(readlink "$bin/$n")" = "$(target "$n")"
    test -x "$bin/$n"
done
if test "$2" = restore; then
    absent "$dest.disabled.$$"
    for n in $names; do unlink "$bin/$n"; done
    mv "$dest" "$dest.disabled.$$"
    echo "Saved $dest.disabled.$$"
fi
echo "$1 $2 OK"
