#!/system/bin/sh
# Run only from the Trierarch internal terminal. One foreground connection.
set -eu
cd "$HOME"
case "$1" in ''|*[!0-9]*) exit 2;; esac
cli() { "$TRIERARCH_NATIVE_LIB_DIR/libtrierarch-cli.so" "$@"; }
fifo=rootfs/trierarch-arch/tmp/rm9s-mode
test -p "$fifo"
test -s config/profiles/slider.toml
# Only exact verbs can be sent. A lost connection never terminates a session.
curl --noproxy '*' -NfsS --connect-timeout 4 "http://127.0.0.1:$1/slider" |
while IFS= read -r request; do
    case "$request" in
        start)
            if ! pidof Hyprland >/dev/null; then cli run slider || :; fi ;;
        resume)
            if pidof Hyprland >/dev/null; then cli open slider || :; fi ;;
        idle-exit)
            if pidof Hyprland >/dev/null; then
                timeout 2 sh -c 'echo idle-exit > "$1"' sh "$fifo" || :
            fi ;;
        finish)
            if ! pidof Hyprland >/dev/null; then cli stop slider || :; fi ;;
    esac
done
