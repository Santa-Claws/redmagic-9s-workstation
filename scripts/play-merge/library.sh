# Sourced by compile.sh after the framework check. Host-only, no APK or installer.
(
    work=$(mktemp -d "$build/library.XXXXXXXX")
    cd "$work"
    if [[ $play_sources == restricted ]]; then
        cp -R "$src/packages/apps/GmsCompat/lib"/{src,jarjar-rules.txt} .
    else
        [[ $play_sources == review ]]
        archive=platform_packages_apps_GmsCompat.tar.gz
        cp "$donor/inputs/$archive" .
        grep -F "  $archive" "$here/../play/inputs.sha256" | sha256sum --check --quiet -
        root=platform_packages_apps_GmsCompat-9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6
        tar -xzf "$archive" --strip-components=2 "$root/lib/src" "$root/lib/jarjar-rules.txt"
    fi
    tools="$out/host/linux-x86"
    appsearch="$base/packages/modules/AppSearch"
    processor="$appsearch/safeparcel-processor/safeparcel-annotation-processor/linux_glibc_common/withres/safeparcel-annotation-processor.jar"
    safeparcel="$orig/packages/modules/AppSearch/framework/java/android/app/appsearch/safeparcel"
    mkdir gen creators classes
    mapfile -d '' interfaces < <(find src -name '*.aidl' -print0)
    test "${#interfaces[@]}" = 4
    "$build/aidl" --lang=java -Isrc -p"$out/soong/framework.aidl" -ogen "${interfaces[@]}"
    "$tools/bin/aconfig" create-java-lib --mode exported \
        --cache "$appsearch/flags/appsearch_aconfig_flags/aconfig-cache.pb" --out gen
    find src gen -name '*.java' >sources
    # Compile the other two framework interfaces separately from the library.
    mkdir contracts
    "$build/aidl" --lang=java -I"$src/frameworks/base/core/java" \
        -I"$orig/frameworks/base/telephony/java" -I"$orig/frameworks/base/graphics/java" \
        -I"$orig/frameworks/native/libs/permission/aidl" -I"$build/includes" \
        -p"$out/soong/framework.aidl" -ocontracts \
        "$build/includes/android/app/IActivityManager.aidl" \
        "$orig/frameworks/base/telephony/java/com/android/internal/telephony/ICarrierConfigLoader.aidl"
    mapfile -d '' proxies < <(find contracts -name '*.java' -print0)
    test "${#proxies[@]}" = 2
    for proxy in "${proxies[@]}" "$build/gen/android/content/pm/IPackageManager.java"; do
        grep -Fq 'public static class Proxy implements' "$proxy"
        grep -Fq 'protected Proxy(android.os.IBinder remote)' "$proxy"
    done
    javac -J-Xmx768m -proc:none -Xlint:-dep-ann -source 17 -target 17 --system "$system" \
        --patch-module java.base="$build/base" -cp "$build/classes:$framework" \
        -d api "${proxies[@]}"
    javac -J-Xmx768m -source 17 -target 17 -XDstringConcat=inline --system "$system" \
        --patch-module java.base="$build/base" -cp "api:$build/classes:$framework" \
        -processorpath "$processor" -processor android.app.appsearch.safeparcel.SafeParcelProcessor \
        -s creators -d classes "$safeparcel"/*.java @sources
    test -s creators/com/google/android/gms/constellation/VerifyPhoneNumberRequestCreator.java
    test -s classes/app/grapheneos/gmscompat/lib/GmsCompatLibImpl.class
    jar cf library.jar -C classes .
    java -jar "$tools/framework/jarjar.jar" process jarjar-rules.txt library.jar relocated.jar
    jar tf relocated.jar >entries
    grep -Fxq 'app/grapheneos/gmscompat/safeparcel/lib/SafeParcelable.class' entries
    if grep -q '^android/app/appsearch/safeparcel/' entries; then
        echo 'Unrelocated SafeParcel classes' >&2
        exit 1
    fi
    echo "Compiled $(find classes -name '*.class' | wc -l) GmsCompatLib and dependency classes"
)
