# Sourced at the end of compile.sh. Recompile only the restricted source set.
(
    set -euo pipefail
    play_sources=restricted
    review=$build
    build=$(mktemp -d "$review/restricted.XXXXXXXX")
    python3 -IB "$here/api-replay/materialize.py" "$orig" "$review/overlay" "$build/overlay" --restricted
    src=$build/overlay/tree
    export PATH="$orig/prebuilts/jdk/jdk21/linux-x86/bin:$PATH"
    cd "$src"
    # Resource inputs are byte-identical. Nothing from the review classpath or
    # its extra libcore changes is eligible for compilation here.
    for file in AndroidManifest.xml res/values/config.xml; do
        test ! -e "$res/$file"
        cmp "$orig/$res/$file" "$review/review/$res/$file"
    done
    for file in res/values/{config_ext,strings}.xml res/layout/app_{error,anr}_dialog.xml; do
        cmp "$res/$file" "$review/review/$res/$file"
    done
    test "$(find "$res" -type f | wc -l)" = 4
    test "$(find "$review/review/$res"/res/{layout,values} -name '*.xml' | wc -l)" = 5
    mkdir -p "$build"/{includes,gen/android,gen/com/android/internal,base/android/annotation}
    cp "$review"/{package.apk,flags} "$build/"
    cp "$review/gen/android"/{R,Manifest}.java "$build/gen/android/"
    cp "$review/gen/com/android/internal/R.java" "$build/gen/com/android/internal/"
    cp "$review/base/android/annotation/SuppressLint.class" "$build/base/android/annotation/"
    cmp system/tools/aidl/generate_java_binder.cpp "$review/review/system/tools/aidl/generate_java_binder.cpp"
    cp "$review/aidl" "$build/"
    (
        cd "$orig/$fw"
        find . -name '*.aidl' -type f -print0 | while IFS= read -r -d '' f; do
            [[ -f "$src/$fw/$f" ]] || printf '%s\0' "$f"
        done | xargs -0 cp --parents -t "$build/includes"
    )
    mapfile -d '' aidls < <(find "$fw" -name '*.aidl' -print0)
    test "${#aidls[@]}" = 12
    "$build/aidl" --lang=java -I"$fw" -I"$orig/frameworks/native/libs/permission/aidl" \
        -I"$build/includes" -p"$out/soong/framework.aidl" -o"$build/gen" "${aidls[@]}"
    for name in IPackageInstaller IPermissionManager IUsbManager; do
        test -z "$(find "$build/gen" -name "$name.java" -print -quit)"
    done
    mapfile -d '' core < <(find "$fw" frameworks/base/location/java -name '*.java' -print0)
    mapfile -d '' generated < <(find "$build/gen" -name '*.java' -print0)
    mapfile -d '' services < <(find frameworks/base/services/core/java -name '*.java' -print0)
    test "${#core[@]}" = 126
    test "${#generated[@]}" = 16
    test "${#services[@]}" = 37
    javac -J-Xmx1g "${opts[@]}" --patch-module java.base="$build/base" \
        -d "$build/classes" "${core[@]}" "${generated[@]}"
    javac -J-Xmx3g "${opts[@]}" --patch-module java.base="$build/base" \
        -cp "$build/classes:$framework:$server" -d "$build/server" "${services[@]}"
    for cls in android/content/pm/GosPackageState android/app/StorageScope \
               android/app/compat/gms/GmsCompat com/android/internal/gmscompat/GmsCompatLib; do
        test -s "$build/classes/$cls.class"
    done
    for cls in android/app/{PendingIntent,BroadcastOptions} android/os/{BinderProxy,PowerExemptionManager}; do
        test ! -e "$build/classes/$cls.class"
    done
    test -s "$build/server/com/android/server/pm/PackageManagerService.class"
    echo "Restricted candidate compiled $(find "$build/classes" -name '*.class' | wc -l) framework and $(find "$build/server" -name '*.class' | wc -l) system server classes"
    source "$here/wiring.sh"
    source "$here/wiring-settings.sh"
    source "$here/library.sh"
    source "$here/companion.sh"
    mapfile -d '' library < <(find "$build" -mindepth 1 -maxdepth 1 -type d -name 'library.*' -print0)
    test "${#library[@]}" = 1
    python3 -IB "$here/hidden-check/probe.py" "$orig" "$out" "$build/overlay" "$build" "${library[0]}"
    mapfile -d '' apps < <(find "$build" -mindepth 1 -maxdepth 1 -type d -name 'companion.????????' -print0)
    test "${#apps[@]}" = 1
    python3 -IB "$here/public-companion/check.py" "$orig" "$out" "$build/overlay"
    python3 -IB "$here/public-companion/full.py" "$orig" "$out" "$build/overlay" "$build" "${apps[0]}"
    python3 -IB "$here/public-observer/run.py" "$orig" "$out" "$build" "${apps[0]}"
    echo "Restricted host checks passed. Runtime eligibility remains disabled."
)
