# Sourced by compile.sh. Unsigned resources and code stay separate in a disposable directory.
(
    dest=$(mktemp -d "$build/companion.XXXXXXXX")
    cd "$dest"
    pkg=app/grapheneos/gmscompat
    if [[ $play_sources == restricted ]]; then
        cp -R "$src/packages/apps/GmsCompat"/{src,res,assets,AndroidManifest.xml,jarjar-rules.txt} .
    else
        [[ $play_sources == review ]]
        archive=platform_packages_apps_GmsCompat.tar.gz
        cp "$donor/inputs/$archive" .
        grep -F "  $archive" "$here/../play/inputs.sha256" | sha256sum --check --quiet -
        root=platform_packages_apps_GmsCompat-9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6
        tar -xzf "$archive" --strip-components=1 "$root/src" "$root/res" "$root/AndroidManifest.xml" "$root/jarjar-rules.txt" "$root/gmscompat_config" "$root/Android.bp"
        cp "$rpc"/{RpcProvider.kt,Role.kt,transactions/BinderGms2Gca.kt,transactions/BinderClientOfGmsCore2Gca.kt} "src/$pkg/"
        python3 -I "$here/companion.py"
        python3 -I "$here/pending.py"
        python3 -I "$here/settings.py"
        JAVA_HOME="$orig/prebuilts/jdk/jdk21/linux-x86" bash "$here/settings-tests/run.sh" "$orig/external/kotlinc"
    fi
    tools="$out/host/linux-x86"
    appsearch="$base/packages/modules/AppSearch"
    processor="$appsearch/safeparcel-processor/safeparcel-annotation-processor/linux_glibc_common/withres/safeparcel-annotation-processor.jar"
    safeparcel="$orig/packages/modules/AppSearch/framework/java/android/app/appsearch/safeparcel"
    mkdir gen creators classes
    mapfile -d '' interfaces < <(find src -name '*.aidl' -print0)
    test "${#interfaces[@]}" = 24
    "$build/aidl" --lang=java -Isrc -p"$out/soong/framework.aidl" -ogen "${interfaces[@]}"
    "$tools/bin/aconfig" create-java-lib --mode exported \
        --cache "$appsearch/flags/appsearch_aconfig_flags/aconfig-cache.pb" --out gen
    python3 -I "$here/deps.py" "$base" >dependencies
    grep '/package-res.apk$' dependencies >resources
    deps=$(grep -F '.jar' dependencies |paste -sd:)
    "$aapt" compile --dir res -o resources.zip
    "$aapt" link -A assets -I "$build/package.apk" --auto-add-overlay --no-static-lib-packages --java gen --manifest AndroidManifest.xml --min-sdk-version 36 --target-sdk-version 36 -o unsigned.apk -R @resources -R resources.zip
    python3 -I "$here/companion.py" --verify
    source "$here/parser.sh" "$dest"
    cp="$build/classes:$framework:$deps"
    kotlin=$orig/external/kotlinc
    find src gen -name '*.java' ! -name R.java >sources
    echo "gen/$pkg/R.java" >>sources
    find src -name '*.kt' >kotlin-sources
    JAVA_HOME="$orig/prebuilts/jdk/jdk21/linux-x86" "$kotlin/bin/kotlinc" \
        -J-Xmx1400m -jvm-target 17 -Xplugin="$kotlin/lib/kotlinx-serialization-compiler-plugin.jar" \
        -cp "$cp" -d kotlin-out @kotlin-sources @sources "$safeparcel"/*.java
    javac -J-Xmx768m -source 17 -target 17 -XDstringConcat=inline --system "$system" \
        --patch-module java.base="$build/base" -cp "kotlin-out:$kotlin/lib/kotlin-stdlib.jar:$cp" \
        -processorpath "$processor" -processor android.app.appsearch.safeparcel.SafeParcelProcessor \
        -s creators -d classes "$safeparcel"/*.java @sources
    jar cf companion.jar -C classes . -C kotlin-out .
    java -jar "$tools/framework/jarjar.jar" process jarjar-rules.txt companion.jar relocated.jar
    jar tf relocated.jar >entries
    for cls in StorePrompt RoleKt BinderGms2Gca BinderClientOfGmsCore2Gca App RpcProvider MainActivity \
               safeparcel/SafeParcelable location/GLocationService 'NavRoute$PlayServicesConfig$$serializer'; do
        grep -Fxq "$pkg/$cls.class" entries
    done
    grep -Fxq 'com/google/android/gms/location/LocationRequestCreator.class' entries
    if grep -Eq '(^android/app/appsearch/safeparcel/|(^|/)(CallerKt|HandlesKt)\.class$)' entries; then
        echo 'Unexpected companion classes' >&2
        exit 1
    fi
    mkdir dex
    "$tools/bin/d8" --min-api 36 --release --output dex relocated.jar
    test "$(head -c3 dex/classes.dex)" = dex
    echo "Companion AIDL, resources, Kotlin, Java and DEX passed ($(grep -c '\.class$' entries) classes, no bundled libraries)"
)
