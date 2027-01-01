# Source after framework and Owner Settings transforms in compile.sh.
(
    set -euo pipefail
    dir=$(mktemp -d "$build/owner-settings.XXXXXXXX")
    app=$dir/app
    cp -R "$build/overlay/tree/packages/apps/Settings" "$app"
    for name in AndroidManifest.xml res/xml/private_space_settings.xml res/values/attrs.xml; do
        if [[ $play_sources == restricted ]]; then
            test ! -e "$src/packages/apps/Settings/$name"
        else
            cmp "$src/packages/apps/Settings/$name" "$orig/packages/apps/Settings/$name"
        fi
        cp "$orig/packages/apps/Settings/$name" "$app/$name"
    done
    root=$base/packages/apps/Settings
    core=$root/Settings-core/android_common
    prod=$root/Settings/android_common
    cd "$out/.."
    cp_args=$(paste -sd: "$core/turbine/classpath.rsp")
    mapfile -t sources < <(find "$app/src" -name '*.java' | LC_ALL=C sort)
    test "${#sources[@]}" = 5
    javac -J-Xmx1g "${opts[@]}" --patch-module java.base="$build/base" \
        -cp "$build/classes:$framework:$core/turbine/Settings-core.jar:$cp_args" \
        -d "$dir/classes" "${sources[@]}"
    for name in "${sources[@]}"; do
        class=${name#"$app/src/"}
        test -s "$dir/classes/${class%.java}.class"
    done

    # Replace only the Settings-core archive, using its original resource order
    # and the rebuilt XML and values from the disposable review.
    mkdir "$dir/flat"
    "$aapt" compile -o "$dir/flat" "$app"/res/{drawable,values,xml}/*.xml
    tr ' ' '\n' < "$prod/aapt2/overlay.list" |
        grep -v '/Settings-core/android_common/package-res.apk$' > "$dir/overlay.list"
    # Remove only resources whose replacements were compiled above.
    find "$dir/flat" -type f -printf '/%f\n' > "$dir/replacing"
    tr ' ' '\n' < "$core/aapt2/overlay.list" |
        grep -Fvf "$dir/replacing" >> "$dir/overlay.list"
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
    for name in apps private_space_settings app_data_usage tiro_nubia top_level_settings top_level_settings_expressive; do
        "$aapt" dump xmltree --file "res/xml/$name.xml" "$dir/settings.apk" > "$dir/$name"
    done
    test "$(grep -Fc '="sandboxed_google_play"' "$dir/apps")" = 1
    test "$(grep -Fc '="com.android.settings.applications.GmsCompatAppController"' "$dir/apps")" = 1
    if grep -Eq 'sandboxed_google_play_(work_profile|private_space)' "$dir/apps" ||
       grep -Eq 'sandboxed_google_play|GmsCompatAppController' "$dir/private_space_settings"; then
        echo 'Unexpected secondary profile link' >&2
        exit 1
    fi
    for name in top_level_settings top_level_settings_expressive; do
        test "$(grep -Fc '="top_level_nubia"' "$dir/$name")" = 1
        test "$(grep -Fc '="com.android.settings.nubia.NubiaDashboardFragment"' "$dir/$name")" = 1
    done
    for key in tiro_nubia_fan tiro_nubia_triggers; do
        test "$(grep -Fc "=\"$key\"" "$dir/tiro_nubia")" = 1
    done
    test "$(grep -Fc '="tiro_vpn_settings"' "$dir/app_data_usage")" = 1
    test "$(grep -Fc '="com.android.settings.vpn2.VpnSettings"' "$dir/app_data_usage")" = 1
    echo 'Owner link, Nubia controls and VPN summary compiled together and passed resource checks'
)
