#!/system/bin/sh
# Android 16 Lineage 23.2. Feed to adb shell -T sh -s. Print no raw system data.
set -eu
exec 2>/dev/null
export LC_ALL=C

check() {
    [ "$(getprop ro.product.device)" = NX769J ] || return 1
    case "$(getprop ro.lineage.version)" in 23.2-*-tiro) ;; *) return 1 ;; esac
    [ "$(getenforce)" = Enforcing ] || return 1
    [ "$(am get-current-user </dev/null)" = 0 ] || return 1
}

# Resolve only the ordinary Owner packages listed here. Require an exclusive
# UID, including for Tailscale. Discard all other packages on the device.
identities() {
    cmd package list packages --user 0 -U </dev/null | awk '
    BEGIN {
        name[1]="org.redmagicworkstation.desktop"
        name[2]="org.redmagicworkstation.archterminal"
        name[3]="app.trierarch"
        name[4]="com.termux"
        name[5]="com.tailscale.ipn"
    }
    {
        if (NF != 2 || $1 !~ /^package:.+/ || $2 !~ /^uid:[0-9]+$/) bad=1
        id=substr($2,5)
        count[id]++
        for (n=1;n<=5;n++) if ($1=="package:" name[n]) {
            if (id !~ /^1[0-9][0-9][0-9][0-9]$/ || uid[n]) bad=1
            uid[n]=id
        }
    }
    END {
        if (bad || !uid[5]) exit 1
        for (n=1;n<=5;n++) {
            if (uid[n] && count[uid[n]]!=1) exit 1
            printf "%s%d", (n==1?"":","), uid[n]+0
        }
    }'
}

# Limit membership to an unambiguous, connected VPN owned by that UID.
# UidRange.toString uses start-stop. A singleton can use the Uid: form.
vpn() {
    dumpsys connectivity </dev/null | awk -v ids="$ids" '
    BEGIN {split(ids,id,",")}
    /^Current Networks:$/ {if (phase) bad=1; phase=1; next}
    /^Status for known UIDs:$/ {if (phase!=1) bad=1; phase=2; next}
    phase==1 && /^  NetworkAgentInfo\{/ && / ni\{VPN / {
        if (++vpnCount!=1 || !/ ni\{VPN CONNECTED / || / destroyed / ||
                split($0,fields,/  nc\{/)!=2 ||
                split(fields[2],tail,/\}  factorySerialNumber=/)!=2) {bad=1; next}
        caps=tail[1]
        if (split(caps,transport,/Transports: /)!=2 ||
                transport[2] !~ /^([A-Z_]+\|)*VPN(\|| )/ ||
                split(caps,owner,/ OwnerUid: /)!=2 ||
                index(owner[2],id[5] " ")!=1 || caps ~ / AllowedUids:/ ||
                split(owner[1],list,/ Uids?: /)!=2) {bad=1; next}
        ranges=list[2]
        if (owner[1] ~ / Uid: [0-9]+$/) ranges=ranges "-" ranges
        else if (ranges ~ /^<\{[0-9]+-[0-9]+(, [0-9]+-[0-9]+)*\}>$/)
            ranges=substr(ranges,3,length(ranges)-4)
        else if (ranges=="<{}>") ranges=""
        else {bad=1; next}
        num=split(ranges,r,/, /)
        for (j=1;j<=num;j++) {
            split(r[j],limits,/-/)
            lo=limits[1]+0; hi=limits[2]+0
            if (lo>hi || hi>2147483647) bad=1
            for (n=1;n<=4;n++) if (id[n]>=lo && id[n]<=hi && ++included[n]>1) bad=1
        }
    }
    END {
        if (bad || phase!=2 || vpnCount!=1) exit 1
        for (n=1;n<=4;n++) printf "%s%s", (n==1?"":","), (included[n]?"included":"outside")
    }'
}

# Zero is omitted in this Lineage branch. Only default to zero after the
# entire UID section, including both sentinels, has been parsed successfully.
policy() {
    dumpsys netpolicy </dev/null | awk -v ids="$ids" '
    BEGIN {split(ids,id,",")}
    /^Policy for UIDs:$/ {if (phase) bad=1; phase=1; next}
    /^Status for all known UIDs:$/ {
        if (phase!=1 && phase!=2) bad=1
        phase=3; next
    }
    phase==1 && (/^$/ || /^(Power save whitelist( \(except idle\))? app ids|App idle whitelist app ids|Default restrict background allowlist uids( revoked by users)?|Low Power Standby allowlist uids):$/) {
        phase=2; next
    }
    phase==2 && / policy=/ {bad=1}
    phase==1 {
        if ($0 !~ /^  UID=[0-9]+ policy=[0-9]+ \(.*\)$/) {bad=1; next}
        key=substr($1,5)
        value=substr($2,8)
        if (key ~ /^0[0-9]/ || value ~ /^0[0-9]/ || value+0>2147483647) bad=1
        for (n=1;n<=4;n++) if (id[n]==key) {
            if (seen[n]++) bad=1
            mask[n]=value
        }
    }
    END {
        if (bad || phase!=3) exit 1
        for (n=1;n<=4;n++) printf "%s%d", (n==1?"":","), mask[n]+0
    }'
}

summary() {
    ps -A -o UID,STAT,NAME </dev/null | awk -v ids="$ids" -v membership="$membership" -v masks="$masks" '
    BEGIN {
        if (split(ids,id,",")!=5 || split(membership,vpn,",")!=4 ||
                split(masks,mask,",")!=4) bad=1
        split("Desktop Terminal Trierarch Termux",label," ")
    }
    NR==1 {if (NF!=3 || $1!="UID" || $2!="STAT" || $3!="NAME") bad=1; next}
    NF>=3 && $1 ~ /^[0-9]+$/ {
        for (n=1;n<=4;n++) if (id[n] && $1==id[n]) {
            if ($2 ~ /^Z/) {zombies[n]++; continue}
            procs[n]++
            if ($3=="Hyprland") compositor[n]++
            if ($3=="libproot.so" || $3=="proot") proot[n]++
        }
    }
    END {
        if (bad || NR<=1) exit 1
        for (n=1;n<=4;n++) {
            if (!id[n]) {print label[n] " absent"; continue}
            printf "%s tailscale_uid=%s policy=0x%x live=%d exited=%d proot=%d hyprland=%d\n",
                label[n],vpn[n],mask[n],procs[n],zombies[n],proot[n],compositor[n]
        }
    }'
}

check
ids=$(identities)
membership=$(vpn)
masks=$(policy)
rows=$(summary)
[ "$(vpn)" = "$membership" ] && [ "$(policy)" = "$masks" ] || exit 1
[ "$(identities)" = "$ids" ] || exit 1
check
printf '%s\n' "$rows"
