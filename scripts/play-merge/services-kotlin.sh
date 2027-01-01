# Source after javac of the staged server classes. Host compilation only.
(
    work=$(mktemp -d "$build/permissions.XXXXXXXX")
    cd "$work"
    export JAVA_HOME="$orig/prebuilts/jdk/jdk21/linux-x86"
    export ANDROID_PREFS_ROOT="$work/prefs"
    kotlinc="$orig/external/kotlinc/bin/kotlinc"
    flags=(-J-Xmx2g -jvm-target 21 -Xjvm-default=all -no-stdlib -no-reflect -no-jdk)
    permission="$base/frameworks/base/services/permission/services.permission-pre-jarjar/android_common"
    controller="$base/packages/modules/Permission/PermissionController/PermissionController-lib/android_common_apex31"

    # Reuse the frozen per-module classpaths as data, never as compiler options.
    classpath() {
        local entry abs
        local -a entries
        read -r -a entries < "$1/kotlinc/classpath.rsp"
        for entry in "${entries[@]}"; do
            [[ $entry == out/soong/.intermediates/*.jar ]] || return 1
            abs=$(realpath -e "$base/${entry#out/soong/.intermediates/}") || return 1
            [[ $abs == "$base/"* && -f $abs ]] || return 1
            printf ':%s' "$abs"
        done
    }

    # Internal declarations require compiling the complete Kotlin module.
    dir=frameworks/base/services/permission/java
    kotlin=()
    while IFS= read -r -d '' file; do
        [[ -f "$src/${file#"$orig/"}" ]] || kotlin+=("$file")
    done < <(find "$orig/$dir" -name '*.kt' -print0)
    mapfile -d '' staged < <(find "$src/$dir" -name '*.kt' -print0)
    test "${#staged[@]}" = 2
    for file in "${staged[@]}"; do
        cmp "$file" "$orig/${file#"$src/"}"
    done
    service_cp=$(classpath "$permission")
    "$kotlinc" "${flags[@]}" -Xno-call-assertions -Xno-param-assertions -Xno-receiver-assertions \
        -cp "$build/server:$build/classes:$framework:$server$service_cp" \
        -d services "${kotlin[@]}" "${staged[@]}"
    for name in AppIdPermissionPolicy PermissionService; do
        test -s "services/com/android/server/permission/access/permission/$name.class"
    done
    echo "Compiled $(find services -name '*.class' | wc -l) permission service classes"

    # PermissionController targets system_current. Overlay only its changed
    # framework dependencies, regenerated from API signatures by Metalava.
    controller_cp=$(classpath "$controller")
    "$out/host/linux-x86/bin/metalava" -J-XX:TieredStopAtLevel=1 \
        --source-files "$src"/frameworks/base/core/api/{current,system-current}.txt \
        --quiet --include-annotations --stubs stubs
    javac_flags=(-XDstringConcat=inline --system "$system" --patch-module java.base="$build/base" -proc:none)
    "$JAVA_HOME/bin/javac" "${javac_flags[@]}" -cp "${controller_cp#:}" -d api \
        stubs/android/content/{Context,pm/AppPermissionUtils,pm/GosPackageState}.java \
        stubs/android/{app/compat/gms/GmsCompat,ext/PackageId}.java
    cp="api:$controller/kotlin/PermissionController-lib.jar:$controller/javac/PermissionController-lib.jar$controller_cp"
    app="$src/packages/modules/Permission/PermissionController/src"
    mapfile -d '' kt < <(find "$app" -name '*.kt' -print0)
    mapfile -d '' java < <(find "$app" -name '*.java' -print0)
    cmp "$app/com/android/permissioncontroller/permission/utils/KotlinUtils.kt" \
        "$orig/packages/modules/Permission/PermissionController/src/com/android/permissioncontroller/permission/utils/KotlinUtils.kt"
    test "${#kt[@]}" = 3
    test "${#java[@]}" = 2
    "$kotlinc" "${flags[@]}" -Werror -Xsuppress-version-warnings -opt-in=kotlinx.coroutines.DelicateCoroutinesApi \
        -cp "$cp" -d controller "${kt[@]}"
    "$JAVA_HOME/bin/javac" "${javac_flags[@]}" -cp "controller:$cp" -d controller "${java[@]}"
    test -s controller/PackageManagerUtilsKt.class
    for name in permission/utils/KotlinUtils permission/ui/GrantPermissionsActivity \
                ext/BaseSettingsActivity ext/PreferenceFragementUtilsKt; do
        test -s "controller/com/android/permissioncontroller/$name.class"
    done
    echo "Compiled $(find controller -name '*.class' | wc -l) PermissionController classes against system API stubs"
)
