# Source in compile.sh after compiling services/core. No product or device writes.
(
    set -euo pipefail
    dir=$(mktemp -d "$build/wiring.XXXXXXXX")
    cd "$src/frameworks/base"
    # core-all-system-modules exposes a narrower ZoneInfoDb. Use the exact
    # frozen ICU implementation for javac, with no hand-written stubs.
    icu="$base/external/icu/android_icu4j/core-icu4j/android_common/combined/core-icu4j.jar"
    impl="$base/frameworks/base/services/services.impl/android_common/turbine-combined/services.impl.jar"
    test -s "$icu"
    test -s "$impl"
    compiler=(javac -J-Xmx1g "${opts[@]}" --patch-module "java.base=$build/base:$icu")
    # Regenerate this parent class. Frozen IMediaHTTPConnection.Stub has a
    # private Proxy, which can mask a name clash when compiling its subclass.
    mkdir "$dir/gen"
    "$build/aidl" --lang=java -I"$orig/frameworks/base/media/java" \
        -p"$out/soong/framework.aidl" -o"$dir/gen" \
        "$orig/frameworks/base/media/java/android/media/IMediaHTTPConnection.aidl"
    extra_roots=(media/java telephony apex/jobscheduler)
    service_roots=(services/java)
    apps=(SettingsProvider ExternalStorageProvider)
    if [[ $play_sources == review ]]; then
        extra_roots+=(telecomm)
        service_roots+=(services/usb services/companion)
        apps+=(SystemUI)
    fi
    mapfile -d '' extra < <(find "${extra_roots[@]}" -name '*.java' -print0)
    if [[ $play_sources == restricted ]]; then test "${#extra[@]}" = 6; fi
    "${compiler[@]}" -cp "$build/classes:$framework" -d "$dir/framework" \
        "$dir/gen/android/media/IMediaHTTPConnection.java" "${extra[@]}"
    cp="$dir/framework:$build/classes:$framework"
    mapfile -d '' main < <(find "${service_roots[@]}" -name '*.java' -print0)
    if [[ $play_sources == restricted ]]; then test "${#main[@]}" = 1; fi
    "${compiler[@]}" -cp "$build/server:$cp:$server:$impl" -d "$dir/services" "${main[@]}"
    for cls in PackageHooksRegistry PackageExtInit GmsCompatPkgParsingHooks; do
        test -s "$build/server/com/android/server/pm/ext/$cls.class"
    done
    # Confirm the static initializer survived the transforms. Loading a
    # SystemServer class in a host JVM would be unsafe and unrepresentative.
    javap -p -v "$dir/services/com/android/server/SystemServer.class" > "$dir/bytecode"
    sed -n '/^  static {};/,/^}/p' "$dir/bytecode" > "$dir/init"
    check_hook() {
        grep -F 'putstatic' "$dir/init" | grep -F "Field com/android/internal/pm/$1:" >/dev/null
        grep -F "com/android/server/pm/ext/$2:" "$dir/bytecode" | grep -F 'REF_' >/dev/null
    }
    check_hook parsing/pkg/PackageImpl.packageParsingHooksSupplier PackageHooksRegistry.getParsingHooks
    check_hook pkg/parsing/ParsingPackageUtils.packageExtInitSupplier 'PackageExtInit."<init>"'
    check_hook pkg/parsing/ParsingPackageUtils.gmsCompatClientServiceSupplier GmsCompatPkgParsingHooks.maybeCreateClientService
    echo 'SystemServer package parsing, extension and Play service supplier references present'
    for app in "${apps[@]}"; do
        pkg="$base/frameworks/base/packages/$app"
        jar="$pkg/$app/android_common/combined/$app.jar"
        if [[ $app == SystemUI ]]; then
            jar="$pkg/SystemUI-core/android_common/turbine-combined/SystemUI-core.jar"
        fi
        test -s "$jar"
        mapfile -d '' files < <(find "packages/$app/src" -name '*.java' -print0)
        "${compiler[@]}" -cp "$cp:$jar" -d "$dir/$app" "${files[@]}"
    done
    test -s "$dir/SettingsProvider/com/android/providers/settings/SettingsProvider.class"
    test -s "$dir/ExternalStorageProvider/com/android/externalstorage/ExternalStorageProvider.class"
    if [[ $play_sources == review ]]; then
        test -s "$dir/SystemUI/com/android/systemui/screenshot/ImageExporter.class"
    fi
    echo "Compiled $(find "$dir" -name '*.class' | wc -l) additional host classes including providers and regenerated media Binder"
)
