# Internal shell fragment. run.py supplies validated arguments inside unshare.
set -euo pipefail
[[ $# == 4 && $EUID == 0 ]]
read -r inside outside count </proc/self/uid_map
[[ $inside == 0 && $outside != 0 && $count == 1 ]]
d=$1
source_root=$2
overlay=$3
cd "$d"
mount -t overlay overlay -o "ro,userxattr,lowerdir=extras:$overlay:$source_root" "$d/root"
case $4 in
    preview) [[ -r "$d/root/packages/apps/GmsCompat/Android.bp" ]] ;;
    joint)
        [[ ! -e "$d/root/packages/apps/GmsCompat" ]]
        [[ -r "$d/root/frameworks/base/core/java/com/android/internal/gmscompat/GmsCompatApp.java" ]]
        ;;
    *) exit 3 ;;
esac
[[ ! -e "$d/root/vendor/redmagic-private/avb-rsa4096.pem" ]]
exec bwrap --die-with-parent --new-session --unshare-pid --unshare-ipc \
    --unshare-uts --hostname workstation --unshare-net --cap-drop ALL --clearenv \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/bin /sbin \
    --symlink usr/lib /lib --symlink usr/lib /lib64 \
    --ro-bind /sys/devices/system/cpu /sys/devices/system/cpu \
    --ro-bind "$d/etc" /etc --proc /proc --dev /dev --tmpfs /dev/shm \
    --bind "$d/tmp" /tmp --bind "$d/home" /home/build --dir /run --dir /var \
    --ro-bind "$d/root" /src --bind "$d/out" /src/out --chdir /src \
    --setenv HOME /home/build --setenv TMPDIR /tmp --setenv OUT_DIR out \
    --setenv BUILD_USERNAME redmagic --setenv BUILD_HOSTNAME workstation \
    --setenv REDMAGIC_AVB_KEY external/avb/test/data/testkey_rsa4096.pem \
    --setenv GIT_CEILING_DIRECTORIES /src \
    --setenv LC_ALL C --setenv TERM dumb --setenv USER build --setenv LOGNAME build \
    --setenv PATH /usr/bin:/bin \
    /usr/bin/bash --norc --noprofile -c '
        umask 022
        source build/envsetup.sh || exit $?
        build_kernel() { echo "Unexpected kernel build request" >&2; exit 5; }
        check_product lineage_tiro bp4a || exit $?
        [[ "$LINEAGE_BUILD" == tiro ]] || exit 3
        _lunch_meat lineage_tiro bp4a userdebug || exit $?
        [[ "$TARGET_PRODUCT" == lineage_tiro && "$TARGET_RELEASE" == bp4a &&
           "$TARGET_BUILD_VARIANT" == userdebug ]] || exit 4
        m -j6 nothing || exit $?
        printf "graph completed\n" > /tmp/graph-completed
    '
