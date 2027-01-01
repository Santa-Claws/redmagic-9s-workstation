# Sourced after staging the companion. Keep host stand-ins off the Android classpath.
(
    stage=$(realpath "$1")
    cd "$(mktemp -d "$build/parser.XXXXXXXX")"
    jdk="$orig/prebuilts/jdk/jdk25/linux-x86/bin"
    modules=$base/packages/modules
    cp="$build/classes:${framework%%:*}"
    cp+=":$modules/Bluetooth/framework/framework-bluetooth.impl/android_common_apex36/combined/framework-bluetooth.jar"
    cp+=":$modules/Nfc/framework/framework-nfc.impl/android_common_apex36/combined/framework-nfc.jar"
    cp+=":$modules/Wifi/framework/framework-wifi.impl/android_common_apex31/combined/framework-wifi.jar"
    cp+=":$modules/Permission/framework-s/framework-permission-s.impl/android_common_apex31/combined/framework-permission-s.jar"
    asset=$stage/assets/gmscompat_config
    printf '%s  %s\n' e848dc308448578a5b5f221cdac6ff5980ee9abe83dde11c9a46eaada0773244 "$asset" | sha256sum --check --quiet -
    grep -q 'android:versionCode="1009"' "$stage/AndroidManifest.xml"
    grep -qx 'ro.build.version.sdk=36' "$out/target/product/tiro/system/build.prop"
    grep -q 'private final boolean strict = true;' "$stage/src/app/grapheneos/gmscompat/GmsCompatConfigParser.java"
    "$jdk/javac" -proc:none -cp "$cp" -d . "$here"/parser/*.java \
        "$stage/src/app/grapheneos/gmscompat/GmsCompatConfigParser.java"
    "$jdk/java" -cp ".:$cp" PublicApi "$asset"
    "$jdk/java" -cp "api:.:$cp" app.grapheneos.gmscompat.ParserTest "$asset"
)
