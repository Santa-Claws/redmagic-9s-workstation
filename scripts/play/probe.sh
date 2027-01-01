#!/usr/bin/env bash
# Compile donor contracts against the built Lineage hidden-API jars, without Soong edits.
set -euo pipefail
[[ $# == 2 || ( $# == 3 && $3 == --full ) ]] || {
    echo "Usage: $0 LINEAGE STAGE [--full]" >&2
    exit 2
}
out=$(realpath "$1/out")
stage=$(realpath "$2")
lock=$(dirname "$(realpath "${BASH_SOURCE[0]}")")/inputs.sha256
cd "$stage/inputs"
sha256sum --check --quiet "$lock"
diff -u <(cut -c67- "$lock" | LC_ALL=C sort) <(find . ! -type d -printf "%P\n" | LC_ALL=C sort)
build=$(mktemp -d "$stage/.compile.XXXXXXXX")
trap 'rm -rf -- "$build"' EXIT
gen=$build/gen
mkdir "$gen"
fw=fw/core/java
gms=$fw/com/android/internal/gmscompat
mapfile -t interfaces < <(find "$gms" -name '*.aidl' | sort)
[[ ${#interfaces[@]} == 6 ]]
"$out/host/linux-x86/bin/aidl" --lang=java -Iin -I"$fw" -p"$out/soong/framework.aidl" \
    -o"$gen" "${interfaces[@]}"
base=$out/soong/.intermediates
system=$base/libcore/core-all-system-modules/android_common/system
framework=$base/frameworks/base/framework/android_common/turbine-combined/framework.jar
sources=("$fw"/android/os/{BinderDef,BinderWrapper,HybridBinder}.java)
if [[ ${3:-} == --full ]]; then
    mapfile -t extra < <(find "$fw"/android/{ext,app/compat/gms} "$gms" "$gen" -name '*.java' | sort)
else
    sources+=("$fw"/android/ext/PackageId.java
        "$gms"/{GmsInfo,GmsCoreConst,IGmsCompatLib,GmsCompatLib}.java
        "$fw"/android/app/compat/gms/{AndroidAutoPackageFlag,GmsCorePackageFlag,GmsUtils}.java)
    mapfile -t extra < <(find "$gen" -name '*.java' ! -name 'IGca2Gms.java' ! -name 'IGms2Gca.java' | sort)
fi
javac -XDstringConcat=inline -proc:none -source 17 -target 17 --system "$system" -cp "$framework" \
    -d "$build/classes" -Xmaxerrs 500 "${sources[@]}" "${extra[@]}"
mv "$build" "$stage/compiled-${build##*.}"
echo "Compiled ${3:-contract subset} against Lineage"
