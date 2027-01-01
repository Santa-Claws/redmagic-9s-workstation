#!/system/bin/sh
# adb -t ID shell -T sh -s [open] < scripts/privacy/instagram-review.sh
# Keep package dumps, AppOps history and raw errors on the device.
set -eu
fail() { echo "$1" >&2; exit 1; }
[ "$#" -eq 0 ] || { [ "$#" -eq 1 ] && [ "$1" = open ]; } ||
    fail 'Expected no arguments or open'
app=com.instagram.android

guard() {
    [ "$(getprop ro.product.device 2>/dev/null)" = NX769J ] ||
        fail 'Expected NX769J'
    case "$(getprop ro.lineage.version 2>/dev/null)" in
        23.2-*-tiro) ;;
        *) fail 'Expected LineageOS 23.2 for tiro' ;;
    esac
    [ "$(getenforce 2>/dev/null)" = Enforcing ] || fail 'Expected SELinux enforcing'
    [ "$(am get-current-user </dev/null 2>/dev/null)" = 0 ] ||
        fail 'Switch to Owner before reviewing Instagram'
}

guard
pm list packages --user 0 android 2>/dev/null | grep -Fxq package:android ||
    fail 'Cannot inspect Owner packages'
packages=$(pm list packages --user 0 "$app" 2>/dev/null) || fail 'Package lookup failed'
if ! printf '%s\n' "$packages" | grep -Fxq "package:$app"; then
    [ -z "$packages" ] || ! printf '%s\n' "$packages" | grep -qv '^package:' ||
        fail 'Unexpected package lookup response'
    echo 'Instagram absent in Owner. No permissions to review.'
    exit 0
fi

# Restrict the parser to one package, one installed user and its runtime section.
# The indentation follows Lineage 23.2 Settings.dumpRuntimePermissionsLPr.
runtime_grants() {
    state=package
    while IFS= read -r line; do
        case "$state:$line" in
            "package:  Package [$app] "*) state=owner ;;
            'owner:    User 0: '*' installed=true '*) state=runtime ;;
            'owner:  Package ['*) break ;;
            'runtime:      runtime permissions:') state=rows ;;
            'runtime:    User '*|'runtime:  Package ['*) break ;;
            'rows:        android.permission.'*': granted='*)
                perm=${line#*android.permission.}
                perm=${perm%%:*}
                case "$perm" in
                    READ_CONTACTS|WRITE_CONTACTS|GET_ACCOUNTS|READ_MEDIA_IMAGES|\
                    READ_MEDIA_VIDEO|READ_MEDIA_AUDIO|READ_EXTERNAL_STORAGE|\
                    WRITE_EXTERNAL_STORAGE|ACCESS_MEDIA_LOCATION|ACCESS_FINE_LOCATION|\
                    ACCESS_COARSE_LOCATION|ACCESS_BACKGROUND_LOCATION|BLUETOOTH_SCAN|\
                    BLUETOOTH_CONNECT|BLUETOOTH_ADVERTISE|NEARBY_WIFI_DEVICES|\
                    READ_PHONE_STATE|READ_PHONE_NUMBERS|CALL_PHONE|READ_CALL_LOG|\
                    WRITE_CALL_LOG|READ_SMS|SEND_SMS|RECEIVE_SMS) advice='review for denial' ;;
                    CAMERA|RECORD_AUDIO) advice='check use duration in Settings' ;;
                    POST_NOTIFICATIONS|READ_MEDIA_VISUAL_USER_SELECTED) advice='optional' ;;
                    *) continue ;;
                esac
                grant=${line#*: granted=}
                case "${grant%%,*}" in
                    true) printf '%s  granted (%s)\n' "$perm" "$advice" ;;
                    false) printf '%s  denied\n' "$perm" ;;
                    *) return 1 ;;
                esac ;;
            'rows:        '*) ;;
            rows:*) break ;;
        esac
    done
    [ "$state" = rows ]
}

report=$(dumpsys package "$app" 2>/dev/null | runtime_grants) ||
    fail 'Cannot identify Owner runtime grants. Check App info manually.'
echo 'Instagram in Owner — runtime grants'
echo 'Unlisted permissions are unknown. Verify media selection and duration in Settings.'
[ -z "$report" ] || printf '%s\n' "$report"
# A "selected" grant can coexist with other grants or temporary compatibility state.
# The pencil is part of Android's permission screen, when available.
case "$report" in
    *'READ_MEDIA_VISUAL_USER_SELECTED  granted '*)
        echo 'Check Permissions → Photos and videos. A selected grant alone cannot prove limited access.'
        echo 'If Allow limited access is already selected, use its pencil to review the selection.'
        echo 'Changing the access mode can take effect even if you cancel the picker.' ;;
esac
# AppOps can include timestamps, attribution tags and UID overrides. Suppress raw output.
ops=$(cmd appops get --user 0 "$app" MANAGE_EXTERNAL_STORAGE 2>/dev/null) || ops=
case "$ops" in
    *'MANAGE_EXTERNAL_STORAGE: allow'*) echo 'All-files access allowed by AppOps. Review in Settings.' ;;
    *) echo 'All-files access unconfirmed. Check Special app access.' ;;
esac
if [ "${1-}" = open ]; then
    guard
    result=$(am start -W --user 0 -a android.settings.APPLICATION_DETAILS_SETTINGS \
        -p com.android.settings -d "package:$app" </dev/null 2>&1) ||
        fail 'Could not open App info'
    printf '%s\n' "$result" | grep -Fxq 'Status: ok' || fail 'App info launch unconfirmed'
    echo 'Opened App info. Review Permissions, then Wi-Fi & mobile data.'
fi
