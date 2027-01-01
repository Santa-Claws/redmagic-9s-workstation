# Source after framework and Owner Settings transforms in compile.sh.
(
    set -euo pipefail
    dir=$(mktemp -d "$build/owner-settings.XXXXXXXX")
    app=$src/packages/apps/Settings
    root=$base/packages/apps/Settings
    core=$root/Settings-core/android_common
    prod=$root/Settings/android_common
    cd "$out/.."
    pref=("$base"/prebuilts/sdk/current/androidx/m2repository/androidx/preference/preference/*/androidx.preference_preference/android_common/aar/androidx.preference_preference.jar)
    test "${#pref[@]}" = 1
    lib="$base/frameworks/base/packages/SettingsLib/SettingsLib/android_common/turbine-combined/SettingsLib.jar"
    controller=com/android/settings/applications/GmsCompatAppController
    javac -J-Xmx768m "${opts[@]}" --patch-module java.base="$build/base" \
        -cp "$build/classes:$framework:$core/turbine/Settings-core.jar:$pref:$lib" \
        -d "$dir/classes" "$app/src/$controller.java"
    test -s "$dir/classes/$controller.class"

    # Replace only the Settings-core archive, using its original resource order
    # and the rebuilt XML and values from the disposable review.
    mkdir "$dir/flat"
    "$aapt" compile -o "$dir/flat" "$app"/res/{values,xml}/*.xml
    tr ' ' '\n' < "$prod/aapt2/overlay.list" |
        grep -v '/Settings-core/android_common/package-res.apk$' > "$dir/overlay.list"
    tr ' ' '\n' < "$core/aapt2/overlay.list" |
        grep -Ev '/(xml_(apps|private_space_settings)\.xml|values_attrs\.arsc)\.flat$' >> "$dir/overlay.list"
    printf '\n%s\n' "$dir"/flat/* >> "$dir/overlay.list"
    "$out/host/linux-x86/bin/aconfig" dump \
        --cache "$prod/merged_aconfig_files/system_ext/aconfig_merged.pb" \
        --cache "$base/frameworks/base/android.app.supervision.flags-aconfig/aconfig-cache.pb" \
        --cache "$base/frameworks/base/android.view.contentprotection.flags-aconfig/aconfig-cache.pb" \
        --format "{package}.{name}={state:bool}" > "$dir/flags"
    cat "$build/flags" >> "$dir/flags"
    grep -oE 'android:featureFlag="!?[a-zA-Z_0-9.]+"' "$app/AndroidManifest.xml" |
        cut -d'"' -f2 | tr -d '!' | LC_ALL=C sort -u > "$dir/used"
    flags=$(grep -Ff "$dir/used" "$dir/flags" | LC_ALL=C sort -u | paste -sd,)
    "$aapt" link --no-static-lib-packages -I "$build/package.apk" \
        -I "$base/lineage-sdk/org.lineageos.platform-res/android_common/package-res.apk" \
        --min-sdk-version 36 --feature-flags "$flags" -o "$dir/settings.apk" \
        --manifest "$app/AndroidManifest.xml" --no-resource-deduping \
        --no-resource-removal --auto-add-overlay -R @"$dir/overlay.list"
    for name in apps private_space_settings; do
        "$aapt" dump xmltree --file "res/xml/$name.xml" "$dir/settings.apk" > "$dir/$name"
    done
    test "$(grep -Fc '="sandboxed_google_play"' "$dir/apps")" = 1
    test "$(grep -Fc '="com.android.settings.applications.GmsCompatAppController"' "$dir/apps")" = 1
    if grep -Eq 'sandboxed_google_play_(work_profile|private_space)' "$dir/apps" ||
       grep -Eq 'sandboxed_google_play|GmsCompatAppController' "$dir/private_space_settings"; then
        echo 'Unexpected secondary profile link' >&2
        exit 1
    fi
    echo 'Owner-only controller compiled and Settings resource link passed'
)
