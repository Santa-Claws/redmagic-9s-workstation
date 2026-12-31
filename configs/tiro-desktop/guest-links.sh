#!/system/bin/sh
# Inside the Android host's internal shell with slider stopped, never Android root.
set -eu
cd "${TIRO_TEST_TREE:-$HOME/rootfs/trierarch-arch}"
prefix=/data/user/0/app.trierarch/files/rootfs/arch/
for d in usr usr/bin usr/local usr/local/bin etc usr/share usr/share/zoneinfo; do
    test -d "$d" && test ! -L "$d" || exit 1
done
resolve() {
    f=$1
    for i in 1 2 3; do
        test -L "$f" || break
        r=$(readlink "$f")
        case "$r" in "$prefix"*) f=${r#"$prefix"} ;; *) return 1 ;; esac
        case "$f" in *..*|*[!a-zA-Z0-9./_+-]*) return 1 ;; esac
        case "$f" in "$2"*) ;; *) return 1 ;; esac
    done
    test ! -L "$f" && test -f "$f" || return 1
    test "$(realpath "$f")" = "$(pwd -P)/$f" || return 1
    printf '%s\n' "$f"
}
links() {
    printf '%s %s\n' "usr/local/bin/gcc" "../../bin/${gcc##*/}"
    printf '%s %s\n' "usr/local/bin/g++" "../../bin/${gxx##*/}"
    printf '%s %s\n' usr/local/bin/cc gcc usr/local/bin/c++ g++
}
case ${1:-} in
compiler)
    gcc=$(resolve usr/bin/gcc usr/bin/.l2s.aarch64-unknown-linux-gnu-gcc)
    gxx=$(resolve usr/bin/g++ usr/bin/.l2s.aarch64-unknown-linux-gnu-c++)
    test -x "$gcc" && test -x "$gxx" || exit 1
    ;;
clock)
    zone=$(getprop persist.sys.timezone)
    case "$zone" in ''|/*|*..*|*[!a-zA-Z0-9./_+-]*) exit 1 ;; esac
    tz=$(resolve "usr/share/zoneinfo/$zone" usr/share/zoneinfo/)
    test "$(head -c 4 "$tz")" = TZif
    links() { printf '%s %s\n' etc/localtime "../$tz"; }
    ;;
*) exit 1 ;;
esac
case ${2:-} in
apply)
    links | while read -r path dest; do
        test ! -e "$path" && test ! -L "$path" || exit 1
    done
    links | while read -r path dest; do ln -s "$dest" "$path"; done
    ;;
check|restore)
    links | while read -r path dest; do
        test "$(readlink "$path")" = "$dest" || exit 1
    done
    if [ "$2" = check ]; then echo TIRO_LINKS_MATCH; exit 0; fi
    links | while read -r path dest; do
        test "$(readlink "$path")" = "$dest" || exit 1
        unlink "$path"
    done
    ;;
*) exit 1 ;;
esac
echo "TIRO_LINKS_OK $1 $2"
