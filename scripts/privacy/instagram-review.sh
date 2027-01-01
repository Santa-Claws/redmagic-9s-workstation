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

# Keep the current base path and version on-device. Do not reuse the UID of
# an earlier installation, or claim that one package owns a shared UID.
identity() {
    row=$(cmd package list packages --user 0 -3 -U -f --show-versioncode "$app" </dev/null 2>/dev/null) || return 1
    case "$row" in
        "package:/data/app/"*"/base.apk=$app versionCode:"*" uid:1"[0-9][0-9][0-9][0-9]) ;;
        *) return 1 ;;
    esac
    id=${row##*:}
    version=${row##* versionCode:}
    version=${version% uid:*}
    case "$version" in ''|*[!0-9]*) return 1 ;; esac
    owners=$(cmd package list packages --user 0 --uid "$id" -U -f --show-versioncode </dev/null 2>/dev/null) || return 1
    [ "$owners" = "$row" ] || return 1
    printf '%s\n' "$row"
}

# Same strict UID section parser as routing-trial/sample.sh.
policy() {
    state=before
    seen=no
    mask=0
    while IFS= read -r line; do
        case "$line" in
            'Policy for UIDs:')
                [ "$state" = before ] || return 1
                state=rows ;;
            'Status for all known UIDs:')
                [ "$state" = rows ] || [ "$state" = after ] || return 1
                state=end ;;
            *)
                if [ "$state" = after ]; then
                    case "$line" in *' policy='*) return 1 ;; esac
                fi
                [ "$state" = rows ] || continue
                case "$line" in
                    ''|'Power save whitelist (except idle) app ids:'|'Power save whitelist app ids:'|\
                    'App idle whitelist app ids:'|'Default restrict background allowlist uids:'|\
                    'Default restrict background allowlist uids revoked by users:'|\
                    'Low Power Standby allowlist uids:') state=after ;;
                    '  UID='*' policy='*' ('*')')
                        item=${line#'  UID='}
                        key=${item%% *}
                        tail=${item#* policy=}
                        number=${tail%% *}
                        case "$key" in ''|0?*|*[!0-9]*) return 1 ;; esac
                        case "$number" in ''|0?*|*[!0-9]*) return 1 ;; esac
                        [ "$item" = "$key policy=$tail" ] || return 1
                        [ "$key" = "$id" ] || continue
                        [ "$seen" = no ] || return 1
                        seen=yes
                        mask=$number ;;
                    *) return 1 ;;
                esac ;;
        esac
    done
    [ "$state" = end ] || return 1
    printf '%s\n' "$mask"
}

read_mask() {
    dumpsys netpolicy </dev/null 2>/dev/null |
        sed -n '/^Policy for UIDs:$/,/^Status for all known UIDs:$/p' | policy
}

network_report() {
    echo 'Current installation — Lineage data restrictions'
    # Accept only this release's five low/high settings plus the metered allow bit.
    case "$1" in ''|*[!0-9]*|???????*) return 1 ;; esac
    [ "$(($1 & ~0x78005))" = 0 ] && [ "$(($1 & 5))" != 5 ] || return 1
    if [ "$(($1 & 0x40000))" != 0 ]; then
        # Lineage masks the switches while blocked but retains their denial bits.
        wifi=on mobile=on vpn=on
        if [ "$(($1 & 0x8000))" != 0 ]; then wifi=off; fi
        if [ "$(($1 & 0x10000))" != 0 ]; then mobile=off; fi
        if [ "$(($1 & 0x20000))" != 0 ]; then vpn=off; fi
        echo 'Network access is off at the master setting.'
        echo "Saved switches if restored — Wi-Fi $wifi, mobile data $mobile, VPN $vpn."
        case "$wifi $mobile $vpn" in
            'off off on') echo 'Restoring access would request a VPN. Check tunnel coverage and the VPN app list.' ;;
            'off off off') echo 'Restoring access could allow direct traffic over Ethernet.' ;;
            *) echo 'Restoring access could allow direct traffic. Keep access off if you need to prevent it.' ;;
        esac
    else
        if [ "$(($1 & 0x38000))" = 0 ]; then
            echo 'No Wi-Fi, mobile data or VPN denial in the app policy.'
        fi
        if [ "$(($1 & 0x8000))" != 0 ]; then echo 'Wi-Fi denied.'; fi
        if [ "$(($1 & 0x10000))" != 0 ]; then echo 'Mobile data denied.'; fi
        if [ "$(($1 & 0x20000))" != 0 ]; then
            echo 'VPN data denied. This does not select a direct route.'
        elif [ "$(($1 & 0x18000))" = 98304 ]; then
            echo 'VPN required by this policy. Check tunnel coverage and the VPN app list.'
        fi
    fi
    case "$(($1 & 5))" in
        1) echo 'Background data restricted on metered networks.' ;;
        4) echo 'Allowed to use metered background data under Data Saver.' ;;
    esac
    echo 'Settings alone cannot verify routing, existing connections or LAN isolation.'
}

initial=$(identity) || fail 'Cannot identify a unique Instagram installation in Owner.'
id=${initial##*:}
first=$(read_mask) || first=unknown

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

# AppOpsService emits an optional non-default UID override first, then an
# optional package entry. Only the package entry carries TimeUtils history.
# Require the whole response to match before reporting an explicit allow.
all_files_allowed() {
    uid_mode=
    package_mode=
    span='(0|[+-]([0-9]+d)?([0-9]+h)?([0-9]+m)?([0-9]+s)?[0-9]+ms)'
    history="(; time=$span ago)?(; rejectTime=$span ago)?(; duration=$span| [(]running[)])?"
    while IFS= read -r row; do
        case "$row" in
            'Uid mode: MANAGE_EXTERNAL_STORAGE: '*)
                [ -z "$uid_mode$package_mode" ] || return 1
                uid_mode=${row#'Uid mode: MANAGE_EXTERNAL_STORAGE: '}
                case "$uid_mode" in allow|deny|ignore|foreground) ;; *) return 1 ;; esac ;;
            'MANAGE_EXTERNAL_STORAGE: '*)
                [ -z "$package_mode" ] || return 1
                value=${row#'MANAGE_EXTERNAL_STORAGE: '}
                printf '%s\n' "$value" |
                    grep -Eqx "(allow|deny|ignore|foreground|default)$history" || return 1
                package_mode=${value%%;*}
                package_mode=${package_mode%% *} ;;
            *) return 1 ;;
        esac
    done
    [ "${uid_mode:-$package_mode}" = allow ]
}

report=$(dumpsys package "$app" 2>/dev/null | runtime_grants) ||
    fail 'Cannot identify Owner runtime grants. Check App info manually.'
ops=$(cmd appops get --user 0 "$app" MANAGE_EXTERNAL_STORAGE 2>/dev/null) || ops=
second=$(read_mask) || second=unknown
guard
final=$(identity) || fail 'Instagram identity unavailable. Repeat the review.'
[ "$final" = "$initial" ] || fail 'Instagram installation changed. Repeat the review.'
if [ "$first" != "$second" ]; then
    echo 'Network policy changed during review. Check Data usage again.'
elif ! network_report "$second"; then
    echo 'Network restrictions unknown. Check Data usage in App info.'
fi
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
# Report only the saved mode. Never print the AppOps response or history.
if printf '%s\n' "$ops" | all_files_allowed; then
    echo 'All-files AppOps mode reports allow. Verify in Special app access.'
else
    echo 'All-files access unconfirmed. Check Special app access.'
fi
if [ "${1-}" = open ]; then
    guard
    final=$(identity) || fail 'Review this installation again before opening App info.'
    [ "$final" = "$initial" ] || fail 'Instagram changed before launch. Repeat the review.'
    result=$(am start -W --user 0 -a android.settings.APPLICATION_DETAILS_SETTINGS \
        -p com.android.settings -d "package:$app" </dev/null 2>&1) ||
        fail 'Could not open App info'
    printf '%s\n' "$result" | grep -Fxq 'Status: ok' || fail 'App info launch unconfirmed'
    echo 'Opened App info. Review Permissions, then Wi-Fi & mobile data.'
fi
