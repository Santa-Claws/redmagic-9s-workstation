#!/system/bin/sh
# Run via adb shell sh -s [user-id] < scripts/diagnostics/play-boundary.sh
# Report installation and package flags only. No account names or user labels.
set -eu
case "${1-}" in '' ) ;; *[!0-9]*|0|0*) echo 'Expected a secondary decimal user ID' >&2; exit 2;; esac
[ "$#" -le 1 ] || exit 2
echo "SELinux $(getenforce)"
pm get-max-users
for user in 0 "$@"; do
    packages=$(pm list packages --user "$user")
    echo "$packages" | grep -qx 'package:android' || { echo "Cannot inspect user $user" >&2; exit 1; }
    for app in com.google.android.gms com.android.vending com.google.android.gsf; do
        if echo "$packages" | grep -Fxq "package:$app"; then
            echo "user $user $app installed"
            dumpsys package "$app" | grep -E '^    (pkgFlags|flags|privateFlags)=' || echo 'flags unknown'
        else
            echo "user $user $app absent"
        fi
    done
done
