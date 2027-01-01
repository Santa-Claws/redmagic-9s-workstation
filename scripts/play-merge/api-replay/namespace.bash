# Called only by replay.py in an unprivileged mount and network namespace.
set -euo pipefail
[[ $# == 4 && $EUID == 0 ]]
read -r inside outside count </proc/self/uid_map
[[ "$inside" == 0 && "$outside" != 0 && "$count" == 1 ]]
d=$1
cd "$d"
lower="extras:$2"
if [[ $3 != control ]]; then lower="extras:$3:$2"; fi
mount -t overlay overlay -o "ro,userxattr,lowerdir=$lower" "$d/root"
[[ ! -e "$d/root/vendor/redmagic-private/avb-rsa4096.pem" ]]
exec bwrap --die-with-parent --new-session --unshare-pid --unshare-ipc \
    --unshare-uts --hostname workstation --unshare-net --cap-drop ALL --clearenv \
    --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/bin /sbin \
    --symlink usr/lib /lib --symlink usr/lib /lib64 \
    --ro-bind /sys/devices/system/cpu /sys/devices/system/cpu \
    --ro-bind "$d/etc" /etc --proc /proc --dev /dev --tmpfs /dev/shm \
    --bind "$d/tmp" /tmp --bind "$d/home" /home/build --dir /run --dir /var \
    --ro-bind "$d/root" /src --bind "$d/out" /src/out --chdir /src \
    --ro-bind "$d/plan.json" /plan.json --ro-bind "$4" /inside.py \
    --setenv HOME /home/build --setenv TMPDIR /tmp --setenv OUT_DIR out \
    --setenv LC_ALL C --setenv TERM dumb --setenv USER build --setenv LOGNAME build \
    --setenv JAVA_HOME /src/prebuilts/jdk/jdk21/linux-x86 \
    --setenv PATH /src/prebuilts/jdk/jdk21/linux-x86/bin:/usr/bin:/bin \
    /usr/bin/python3 -IB /inside.py --in-namespace
