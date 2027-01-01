#!/usr/bin/env bash
# Host-only. Build unsigned layout fixtures in a disposable directory.
set -euo pipefail
umask 077
[[ $# == 4 ]] || { echo "Usage: $0 FROZEN OUT STAGE DONOR_STAGE" >&2; exit 2; }
here=$(dirname "$(realpath "$0")")
orig=$(realpath "$1")
out=$(realpath "$2")
fw=$(realpath "$3/review/frameworks/base")
inputs=$(realpath "$4/inputs")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
for project in GmsCompat AppCompatConfig; do
    file=platform_packages_apps_$project.tar.gz
    cp "$inputs/$file" .
    grep -F "  $file" "$here/../play/inputs.sha256" | sha256sum --check --quiet -
done
g=platform_packages_apps_GmsCompat-9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6
a=platform_packages_apps_AppCompatConfig-4bcc537aea249d2caf16c5f0425437dde175f979
tar -xzf platform_packages_apps_GmsCompat.tar.gz "$g"/{AndroidManifest.xml,gmscompat_config,config-holder/app}
tar -xzf platform_packages_apps_AppCompatConfig.tar.gz "$a"/{app,generator/proto,generator/src}
tools=$out/host/linux-x86/bin
pb=$out/soong/.intermediates/external/protobuf/libprotobuf-java-full/linux_glibc_common/javac/libprotobuf-java-full.jar
export JAVA_HOME=$orig/prebuilts/jdk/jdk21/linux-x86
jvm=("-Djava.io.tmpdir=$work" "-Duser.home=$work")
mkdir gen
"$tools/aprotoc" -I"$a/generator/proto" --java_out=gen app_compat_config.proto
"$JAVA_HOME/bin/javac" "-J${jvm[0]}" "-J${jvm[1]}" -proc:none -cp "$pb" -d classes gen/com/android/server/os/AppCompatProtos.java
"$orig/external/kotlinc/bin/kotlinc" "-J${jvm[0]}" "-J${jvm[1]}" -jvm-target 17 -cp "classes:$pb" -d kotlin-classes \
    "$a/generator/src/main/kotlin/ConfigGenerator.kt"
cp="$work/classes:$work/kotlin-classes:$pb:$orig/external/kotlinc/lib/kotlin-stdlib.jar"
(cd "$a/generator" && "$JAVA_HOME/bin/java" "${jvm[@]}" -cp "$cp" ConfigGeneratorKt >/dev/null)
"$tools/aprotoc" -I"$a/generator/proto" --decode=AppCompatConfigs app_compat_config.proto \
    <"$a/app_compat_configs.pb" >decoded
python3 -I "$here/config.py" "$tools/aapt2" "$orig/prebuilts/sdk/current/public/android.jar" "$fw" "$g" "$a"
