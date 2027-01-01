#!/usr/bin/env bash
# Compile only. Never install the resulting classes or resources.
set -euo pipefail
umask 077
[[ $# == 5 ]] || { echo "Usage: $0 FROZEN OUT STAGE SCOPES DONOR_STAGE" >&2; exit 2; }
here=$(dirname "$(realpath "$0")")
donor=$(realpath "$5")
scopes=$(realpath "$4")
(cd "$scopes" && sha256sum -c "$here/scopes.sha256")
orig=$(realpath "$1")
out=$(realpath "$2")
src=$(realpath "$3/review")
(
    cd "$src"
    test -z "$(find . ! -type d ! -type f -print -quit)"
    digest=$(find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum)
    [[ $digest == 'bc79ab16a4ad0ba0d69662081f38331a77beb5eb206d234ba6c1a19c6e50c7a0  -' ]] ||
        { echo 'Unexpected merge output. Recheck inputs and adaptations.' >&2; exit 1; }
)
base=$out/soong/.intermediates
system=$base/libcore/core-all-system-modules/android_common/system
framework=$base/frameworks/base/framework/android_common/turbine-combined/framework.jar
ann=("$orig"/prebuilts/sdk/current/androidx/m2repository/androidx/annotation/annotation-jvm/*/annotation-jvm-*[0-9].jar)
framework=$base/frameworks/base/framework-minus-apex/android_common/combined/framework.jar:$framework:$base/external/conscrypt/conscrypt/android_common_apex31/combined/conscrypt.jar:$ann
build=$(mktemp -d)
trap 'rm -rf -- "$build"' EXIT
stage=$(dirname "$src")
python3 -I "$here/held.py" "$orig" "$stage"
bash "$here/config.sh" "$orig" "$out" "$stage" "$donor"
cp -R "$src" "$build/review"
src=$build/review
python3 -I "$here/trim.py" "$orig" "$src" --drop-config-api
python3 -I "$here/appconf.py" "$orig" "$src"
python3 -I "$here/dynamite.py" "$orig" "$src"
python3 -I "$here/authority.py" "$orig" "$src"
python3 -I "$here/owner.py" "$orig" "$src"
cd "$src"
digest=$(find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum)
[[ $digest == '156c8a9851f69d3e9050c2a1b7160acf1c7922826c0485ea549b3fd0f5c9b454  -' ]] ||
    { echo 'Unexpected trimmed source tree.' >&2; exit 1; }
fw=frameworks/base/core/java
cmp "$scopes/StorageScope.java" "$fw/android/app/StorageScope.java"
cmp "$scopes/StorageScopesAppHooks.java" "$fw/com/android/internal/app/StorageScopesAppHooks.java"
mkdir "$build/gen" "$build/includes"
res=frameworks/base/core/res
aapt=$out/host/linux-x86/bin/aapt2
inputs=$base/$res/framework-res/android_common/aapt2
mkdir "$build/flat"
"$aapt" compile -o "$build/flat" "$res"/res/{layout,values}/*.xml
(
    cd "$out/.."
    tr ' ' '\n' < "$inputs/res.list" | grep -Ev '/(values_(config|strings)\.arsc|layout_app_(anr|error)_dialog\.xml)\.flat$' > "$build/res.list"
    printf '\n%s\n' "$build"/flat/* >> "$build/res.list"
    "$out/host/linux-x86/bin/aconfig" dump --cache "$inputs/../merged_aconfig_files/system/aconfig_merged.pb" --cache "$inputs/../merged_aconfig_files/com.android.art/aconfig_merged.pb" --cache "$base/packages/modules/AppSearch/flags/appsearch_aconfig_flags/aconfig-cache.pb" --cache "$base/packages/modules/DeviceLock/flags/devicelock-aconfig-flags/aconfig-cache.pb" --format "{package}.{name}={state:bool}" > "$build/flags"
    grep -oE "android:featureFlag= *\"!?[a-zA-Z_0-9.]+\"" "$src/$res/AndroidManifest.xml" | cut -d '"' -f2 | tr -d "!" | sort -u > "$build/used"
    flags=$(grep -Ff "$build/used" "$build/flags" | paste -sd,)
    "$aapt" link -x --min-sdk-version 36 --feature-flags "$flags" -o "$build/package.apk" --manifest "$src/$res/AndroidManifest.xml" \
        --private-symbols com.android.internal --java "$build/gen" --no-resource-deduping \
        --no-resource-removal --auto-add-overlay \
        @"$build/res.list" -R @"$inputs/overlay.list"
)
(
    cd "$orig/$fw"
    find . -name '*.aidl' -type f -print0 | while IFS= read -r -d '' f; do
        [[ -f "$src/$fw/$f" ]] || printf '%s\0' "$f"
    done | xargs -0 cp --parents -t "$build/includes"
)
source "$here/aidl.sh"
"$build/aidl" --lang=java -I"$fw" -I"$orig/frameworks/native/libs/permission/aidl" -I"$build/includes" -p"$out/soong/framework.aidl" -o"$build/gen" $(find "$fw" -name '*.aidl')
mkdir -p "$build/ann/android/annotation"
cp "$orig/$fw/android/annotation/SuppressLint.java" "$build/ann/android/annotation/"
opts=(-XDstringConcat=inline -proc:none -source 17 -target 17 --system "$system" -cp "$framework" -Xmaxerrs 500)
javac -J-Xmx768m "${opts[@]}" --patch-module java.base=libcore:"$build/ann" "$build/ann/android/annotation/SuppressLint.java" -d "$build/base" $(find libcore -name '*.java')
javac -J-Xmx768m "${opts[@]}" --patch-module java.base="$build/base" -d "$build/classes" $(find "$fw" frameworks/base/location/java "$build/gen" -name '*.java') "$scopes"/{ContactScope,ContactScopes,ContactScopesApi,ContactScopesStorage,ContentProviderRedirector}.java
for file in android/app/compat/gms/GmsCompat com/android/internal/app/StorageScopesAppHooks \
            com/android/internal/gmscompat/sysservice/GmcPackageManager android/content/pm/GosPackageState; do
    test -s "$build/classes/$file.class"
done
echo "Compiled $(find "$build/classes" -name '*.class' | wc -l) framework classes and $(find "$build/base" -name '*.class' | wc -l) runtime classes"
media=$base/packages/providers/MediaProvider
javac -J-Xmx768m "${opts[@]}" --patch-module java.base="$build/base" -cp "$build/classes:$media/apex/framework/framework-mediaprovider.impl/android_common_apex31/combined/framework-mediaprovider.jar:$media/MediaProvider/android_common_apex31/combined/MediaProvider.jar:$framework" -d "$build/providers" "$scopes"/{LocalCallingIdentity,StorageScopesHooks}.java
test -s "$build/providers/com/android/providers/media/StorageScopesHooks.class"
echo "MediaProvider storage hooks compiled"
source "$here/contacts.sh"
service=$base/frameworks/base/services
server=$service/core/services.core.unboosted/android_common/combined/services.core.unboosted.jar
server=$server:$base/art/libartservice/service/service-art.impl/android_common_apex31/combined/service-art.jar:$base/packages/modules/Permission/service/service-permission.impl/android_common_apex31/combined/service-permission.jar:$base/packages/modules/AdServices/sdksandbox/service/service-sdksandbox.impl/android_common_apex33/combined/service-sdksandbox.jar:$base/lineage-sdk/org.lineageos.platform.internal/android_common/turbine-combined/org.lineageos.platform.internal.jar
server=$server:$base/packages/modules/CrashRecovery/service/service-crashrecovery.impl/android_common_apex36/combined/service-crashrecovery.jar:$base/external/protobuf/libprotobuf-java-nano/android_common/turbine-combined/libprotobuf-java-nano.jar
javac -J-Xmx3g "${opts[@]}" --patch-module java.base="$build/base" -cp "$build/classes:$framework:$server" -d "$build/server" $(find frameworks/base/services/core/java -name '*.java')
test -s "$build/server/com/android/server/pm/ext/PackageExtInit.class"
test -s "$build/server/com/android/server/pm/PackageManagerService.class"
echo "Compiled $(find "$build/server" -name '*.class' | wc -l) system server classes"
python3 -I "$here/identity.py" "$build"
source "$here/wiring.sh"
source "$here/wiring-settings.sh"
source "$here/services-kotlin.sh"
source "$here/rpc.sh"
source "$here/library.sh"
source "$here/companion.sh"
