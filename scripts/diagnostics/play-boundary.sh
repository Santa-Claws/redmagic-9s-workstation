#!/system/bin/sh
# Owner only. Report package presence and flags without account or device details.
set -eu
[ "$#" -eq 0 ] || { echo 'Owner probe takes no arguments' >&2; exit 2; }
echo "SELinux $(getenforce)"
packages=$(pm list packages --user 0)
echo "$packages" | grep -qx 'package:android' || { echo 'Cannot inspect Owner' >&2; exit 1; }
for app in com.google.android.gms com.android.vending com.google.android.gsf; do
    if echo "$packages" | grep -Fxq "package:$app"; then
        echo "Owner $app installed"
        dumpsys package "$app" | grep -E '^    (pkgFlags|flags|privateFlags)=' || echo 'flags unknown'
    else
        echo "Owner $app absent"
    fi
done
