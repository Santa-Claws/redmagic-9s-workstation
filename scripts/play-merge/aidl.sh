# Sourced by compile.sh after verifying the reviewed source tree.
# Link the changed translation unit before the static archive, so the linker
# resolves its symbols here instead of extracting the stock generator member.
(
    cd "$build"
    export TMPDIR=$build
    clang=$orig/prebuilts/clang/host/linux-x86/clang-r563880c/bin/clang++.real
    headers=$orig/system/tools/aidl
    generator=$src/system/tools/aidl/generate_java_binder.cpp
    printf '100ee0952dddf0cb29aad58ce64d6d55030e09fce1cd2be06c64040aad008ebf  %s\n' "$generator" |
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
    echo 'package probe; interface IProbe { int ping(int arg); }' >probe/IProbe.aidl
    "$out/host/linux-x86/bin/aidl" --lang=java -I. -ostock probe/IProbe.aidl
    "$build/aidl" --lang=java -I. -oadapted probe/IProbe.aidl
    grep -Fq 'private static class Proxy implements probe.IProbe' stock/probe/IProbe.java
    grep -Fq 'public static class Proxy implements probe.IProbe' adapted/probe/IProbe.java
    # Compare the complete reviewed output except the build-directory-specific command header.
    sed '/^ \* Using: /d' adapted/probe/IProbe.java >reviewed
    echo '65cc5c5168e187611708c0df6da18e4c564acb2c425b540b0234424e1667a455  reviewed' |
        sha256sum --check --quiet -
    cat >Client.java <<'JAVA'
package client;
final class Client extends probe.IProbe.Stub.Proxy {
    Client(android.os.IBinder remote) { super(remote); }
    android.os.IBinder binder() { return mRemote; }
    int pingCode() { return probe.IProbe.Stub.TRANSACTION_ping; }
}
JAVA
    javac -proc:none -source 17 -target 17 --system "$system" -cp "$framework" \
        -d classes adapted/probe/IProbe.java Client.java
    test -s classes/client/Client.class
    echo 'Rebuilt Java Binder generator and verified cross-package proxy access'
)
