#!/usr/bin/env bash
# Invoked in private scratch by run.py, after verification of the complete source set.
set -euo pipefail
umask 077
profile=joint
if [[ $# == 5 && $5 == --services-1011 ]]; then
    profile=services-1011
else
    [[ $# == 4 ]]
fi
orig=$(realpath "$1")
out=$(realpath "$2")
host=$(realpath "$3")
build=$(realpath "$4")
src=$build/tree
base=$out/soong/.intermediates
system=$base/libcore/core-all-system-modules/android_common/system
fw=frameworks/base/core/java
export PATH=$orig/prebuilts/jdk/jdk21/linux-x86/bin:/usr/bin:/bin
cd "$src"
mkdir -p "$build"/{includes,gen,base/android/annotation}
item=base/android/annotation/SuppressLint.class
cp "$host/$item" "$build/$item"
(
    cd "$build"
    sha256sum -c --quiet <<'PINS'
7b295101f7eab24efd47816ff95da3ebd9da9694114dd2c6b7d0df01fe7a3cce  base/android/annotation/SuppressLint.class
PINS
)
(
    cd "$out"
    sha256sum -c --quiet <<'PINS'
2f7c4260143406ab7feb9cf7e27fd6746f512b71250d30e76d271a9f0dcf6324  host/linux-x86/bin/aidl
f23af11abf91115aaa4de52b43248989aab7e730af25337c1784edd53157c825  soong/framework.aidl
PINS
)
(
    cd "$orig/$fw"
    find . -name '*.aidl' -type f -print0 | while IFS= read -r -d '' f; do
        [[ -f "$src/$fw/$f" ]] || printf '%s\0' "$f"
    done | xargs -0 cp --parents -t "$build/includes"
)
mapfile -d '' inputs < <(find "$fw" -name '*.aidl' -print0 | sort -z)
if [[ $profile == joint ]]; then
    [[ ${#inputs[@]} == 12 ]]
else
    [[ ${#inputs[@]} == 11 ]]
fi
"$out/host/linux-x86/bin/aidl" --lang=java --transaction_names --min_sdk_version=current -I"$fw" \
    -I"$orig/frameworks/native/libs/permission/aidl" -I"$build/includes" \
    -p"$out/soong/framework.aidl" -o"$build/gen" "${inputs[@]}"
mapfile -d '' core < <(find "$fw" frameworks/base/location/java -name '*.java' -print0 | sort -z)
mapfile -d '' generated < <(find "$build/gen" -name '*.java' -print0 | sort -z)
if [[ $profile == joint ]]; then
    mapfile -d '' services < <(find frameworks/base/services/core/java -name '*.java' -print0 | sort -z)
    [[ ${#core[@]} == 111 && ${#generated[@]} == 13 && ${#services[@]} == 37 ]]
else
    [[ ${#core[@]} == 115 && ${#generated[@]} == 12 && ! -e frameworks/base/services ]]
fi
# Exclusively the frozen SDK and stock ROM build outputs. No reference framework
# classes, generated API bridge or companion on the classpath.
fwbase=$base/frameworks/base
framework=$fwbase/framework-minus-apex/android_common/combined/framework.jar
framework+=:$fwbase/framework/android_common/turbine-combined/framework.jar
framework+=:$base/external/conscrypt/conscrypt/android_common_apex31/combined/conscrypt.jar
ann=$orig/prebuilts/sdk/current/androidx/m2repository/androidx/annotation/annotation-jvm
framework+=:$ann/1.11.0-alpha01/annotation-jvm-1.11.0-alpha01.jar
server=$fwbase/services/core/services.core.unboosted/android_common/combined/services.core.unboosted.jar
server+=:$base/art/libartservice/service/service-art.impl/android_common_apex31/combined/service-art.jar
server+=:$base/packages/modules/Permission/service/service-permission.impl/android_common_apex31/combined/service-permission.jar
server+=:$base/packages/modules/AdServices/sdksandbox/service/service-sdksandbox.impl/android_common_apex33/combined/service-sdksandbox.jar
server+=:$base/lineage-sdk/org.lineageos.platform.internal/android_common/turbine-combined/org.lineageos.platform.internal.jar
server+=:$base/packages/modules/CrashRecovery/service/service-crashrecovery.impl/android_common_apex36/combined/service-crashrecovery.jar
server+=:$base/external/protobuf/libprotobuf-java-nano/android_common/turbine-combined/libprotobuf-java-nano.jar
IFS=: read -r -a jars <<< "$framework:$server"
for j in "${jars[@]}"; do test -s "$j"; done
opts=(-XDstringConcat=inline -proc:none -source 17 -target 17 --system "$system"
      --patch-module java.base="$build/base" -sourcepath '' -J-XX:ActiveProcessorCount=4)
javac -J-Xmx1g "${opts[@]}" -cp "$framework" -d "$build/classes" "${core[@]}" "${generated[@]}"
if [[ $profile == services-1011 ]]; then
    printf 'Compiled %d platform sources plus %d generated Java files\n' "${#core[@]}" "${#generated[@]}"
    exit 0
fi
javac -J-Xmx3g "${opts[@]}" -cp "$build/classes:$framework:$server" -d "$build/server" "${services[@]}"
printf 'Clean build with %d framework and %d server classes\n' \
    "$(find "$build/classes" -name '*.class' | wc -l)" "$(find "$build/server" -name '*.class' | wc -l)"
