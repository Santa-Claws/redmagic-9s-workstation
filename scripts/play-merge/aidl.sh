# Sourced by compile.sh after verifying the reviewed source tree.
# Link the changed translation unit before the static archive, so the linker
# resolves its symbols here instead of extracting the stock generator member.
(
    cd "$build"
    export TMPDIR=$build
    clang=$orig/prebuilts/clang/host/linux-x86/clang-r563880c/bin/clang++.real
    headers=$orig/system/tools/aidl
    generator=$src/system/tools/aidl/generate_java_binder.cpp
    printf 'e66b9b6c935886332c2f4f746a29723b6d8bc73382ee523830386052890d5dce  %s\n' "$generator" |
        sha256sum --check --quiet -
    sanitize=(-fsanitize=signed-integer-overflow,implicit-integer-sign-change,implicit-integer-truncation
              -fsanitize-minimal-runtime -fno-sanitize-recover=all)
    "$clang" -std=gnu++20 -O1 -fno-rtti -fno-exceptions -stdlib=libc++ "${sanitize[@]}" \
        -I"$headers" -I"$headers/include" -I"$orig/system/libbase/include" \
        -I"$orig/external/googletest/googletest/include" -c "$generator" -o binder.o
    "$clang" -fuse-ld=lld -Wl,--gc-sections "${sanitize[@]}" -nostdlib++ \
        "$base/system/tools/aidl/aidl/linux_glibc_x86_64/obj/system/tools/aidl/main.o" binder.o \
        "$base/system/tools/aidl/libaidl-common/linux_glibc_x86_64_static/libaidl-common.a" \
        "$base/system/libbase/libbase/linux_glibc_x86_64_static/libbase.a" \
        "$base/system/logging/liblog/liblog/linux_glibc_x86_64_static/liblog.a" \
        "$base/external/googletest/googletest/libgtest/linux_glibc_x86_64_static/libgtest.a" \
        -L"$out/host/linux-x86/lib64" -Wl,-rpath,"$out/host/linux-x86/lib64" \
        -lc++ -pthread -ldl -lm -o aidl

    mkdir aidl-test
    cd aidl-test
    mkdir probe
    echo 'package probe; interface IActivityManager { int ping(int arg); }' >probe/IActivityManager.aidl
    fw=$orig/frameworks/base
    contracts=("$fw/core/java/android/app/IActivityManager.aidl"
               "$fw/core/java/android/content/pm/IPackageManager.aidl"
               "$fw/telephony/java/com/android/internal/telephony/ICarrierConfigLoader.aidl"
               "$fw/media/java/android/media/IMediaHTTPConnection.aidl" probe/IActivityManager.aidl)
    generate() {
        "$1" --lang=java -I. -I"$fw/core/java" -I"$fw/telephony/java" -I"$fw/graphics/java" \
            -I"$fw/media/java" -I"$orig/frameworks/native/libs/permission/aidl" \
            -p"$out/soong/framework.aidl" -o"$2" "${contracts[@]}"
        # Only strip the environment-specific compiler command.
        find "$2" -name '*.java' -exec sed -i '/^ \* Using: /d' {} +
    }
    generate "$out/host/linux-x86/bin/aidl" expected
    generate "$build/aidl" adapted
    echo 'package client;' >Clients.java
    for iface in android/app/IActivityManager android/content/pm/IPackageManager \
                 com/android/internal/telephony/ICarrierConfigLoader; do
        file=expected/$iface.java
        grep -Fq 'private static class Proxy implements' "$file"
        grep -Fq 'private android.os.IBinder mRemote;' "$file"
        sed -i -e 's#^    private static class Proxy implements#    /** @hide */\n    public static class Proxy implements#' \
            -e 's/^      Proxy(android.os.IBinder remote)$/      protected Proxy(android.os.IBinder remote)/' "$file"
        cat >>Clients.java <<JAVA
final class Test${iface##*/} extends ${iface//\//.}.Stub.Proxy {
    Test${iface##*/}(android.os.IBinder remote) { super(remote); }
}
JAVA
    done
    diff -ru expected adapted
    grep -Fq 'private static class Proxy implements' adapted/android/media/IMediaHTTPConnection.java
    grep -Fq 'private static class Proxy implements' adapted/probe/IActivityManager.java
    common=(-J-Xmx768m -proc:none -Xlint:-dep-ann -source 17 -target 17 --system "$system" -d classes)
    javac "${common[@]}" -cp "$framework" Clients.java $(find adapted -name '*.java')
    test -s classes/client/TestICarrierConfigLoader.class
    cat >Denied.java <<'JAVA'
package client;
class Denied extends android.media.IMediaHTTPConnection.Stub.Proxy {}
class Limits extends android.app.IActivityManager.Stub.Proxy {
    Limits(android.os.IBinder remote) { super(remote); }
    android.os.IBinder binder() { return mRemote; }
    int code() { return android.app.IActivityManager.Stub.TRANSACTION_startService; }
}
JAVA
    if LC_ALL=C javac "${common[@]}" -XDrawDiagnostics -cp "classes:$framework" Denied.java 2>denied; then
        echo 'Unexpected proxy access' >&2
        exit 1
    fi
    grep -Fq 'compiler.err.report.access: android.media.IMediaHTTPConnection.Stub.Proxy, private' denied
    grep -Fq 'compiler.err.report.access: mRemote, private' denied
    grep -Fq 'compiler.err.not.def.public.cant.access: TRANSACTION_startService' denied
    echo 'Java Binder subclass test passed for three contracts with stock field and transaction visibility'
)
