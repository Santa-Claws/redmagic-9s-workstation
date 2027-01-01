#!/system/bin/sh
# Send using adb shell -T sh -s. Never print dumps, peer names, or raw errors.
set -eu
exec 2>/dev/null
app=org.redmagicworkstation.routecheck

check() {
    [ "$(getprop ro.product.device)" = NX769J ] || exit 1
    case "$(getprop ro.lineage.version)" in
        23.2-*-tiro) ;;
        *) exit 1 ;;
    esac
    [ "$(getenforce)" = Enforcing ] || exit 1
    [ "$(am get-current-user </dev/null)" = 0 ] || exit 1
    row=$(cmd package list packages --user 0 -3 -U "$app" </dev/null) || exit 1
    case "$row" in
        "package:$app uid:1"[0-9][0-9][0-9][0-9]) ;;
        *) exit 1 ;;
    esac
    id=${row##*:}
    [ "$(cmd package list packages --user 0 --uid "$id" -U </dev/null)" = "$row" ] || exit 1
}

# Lineage 23.2 removes zero-valued policies. Accept a missing UID only in a
# complete section and reject malformed or duplicated rows for the probe UID.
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

check
initial=$id
# Restrict the data before passing it to the parser. No files or raw dumps leave the device.
mask=$(dumpsys netpolicy </dev/null |
    sed -n '/^Policy for UIDs:$/,/^Status for all known UIDs:$/p' | policy) || exit 1
check
[ "$id" = "$initial" ] || exit 1
printf '%s %s\n' "$id" "$mask"
