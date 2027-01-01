"""Remove app-process compatibility library execution from the disabled overlay only."""
from hashlib import sha256

INPUT = "a2544c6dd687ef2e28fd16f23f3de9134b169dcad11503c78d1c6040bc6afe39"
OUTPUT = "5de2416b83e911a2d2d485778db7a8a0aeebde39838452a6e90460c09b2a8219"
CORE = "frameworks/base/core/java/"
INTERNAL = CORE + "com/android/internal/gmscompat/"
LIB = INTERNAL + "GmsCompatLib.java"
HOOKS = INTERNAL + "GmsHooks.java"
CONTEXT = CORE + "android/app/ContextImpl.java"
ENTRY = CORE + "android/app/compat/gms/GmsCompat.java"
PROXY = CORE + "android/os/BinderProxy.java"
BINDER = CORE + "android/os/Binder.java"
FROZEN_PROXY = "f9db07a560d0358d1c371d8d793d8fd0970f676f6ff8eec2fb1ee9e51a9e9db7"


def digest(files):
    if type(files) is not dict or len(files) != 343 or any(
            type(k) is not str or not k.isascii() or "\n" in k or "\r" in k or
            type(v) is not bytes for k, v in files.items()):
        raise ValueError("Expected the complete 343-file byte map")
    h = sha256()
    for name, data in sorted(files.items()):
        h.update(f"{sha256(data).hexdigest()}  ./{name}\n".encode("ascii"))
    return h.hexdigest()


def once(source, old, new=b""):
    if source.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r}")
    return source.replace(old, new)


def cut(source, start, end, replacement=b""):
    if source.count(start) != 1:
        raise ValueError(f"Ambiguous start {start!r}")
    i = source.index(start)
    return source[:i] + replacement + source[source.index(end, i + len(start)):]


def transform(frame: dict[str, bytes]) -> dict[str, bytes]:
    if digest(frame) != INPUT:
        raise ValueError("Expected unmodified disabled overlay5")
    result = frame.copy()
    # Retain both independent factory checks, null pins and reentrancy protection.
    # Settings and GmsCompatApp still use this metadata-only gate.
    gate = once(frame[LIB], b"import com.android.internal.util.Preconditions;\n\n")
    result[LIB] = gate[:gate.index(b"\n    private static IGmsCompatLib instance;")] + b"}\n"

    import_lib = b"import com.android.internal.gmscompat.GmsCompatLib;\n"
    imports = import_lib + b"import com.android.internal.gmscompat.IGmsCompatLib;\n"
    result[ENTRY] = once(frame[ENTRY], import_lib)
    result[CONTEXT] = cut(once(frame[CONTEXT], imports),
                          b"        IGmsCompatLib gmcLib = GmsCompatLib.get();",
                          b"        if (mPackageInfo != null) {")

    # Remove the entire optional RCS notification parser, including its Binder dispatch.
    hooks = once(frame[HOOKS], b"        GmsCompatLib.init(ctx, processName);\n\n")
    result[HOOKS] = cut(hooks, b"    public static final String GMS_CONSTELLATION_SERVICE_INTERFACE_DESCRIPTOR",
                        b"    public static IBinder maybeOverrideBinder(")
    binder = once(frame[BINDER], b"    private boolean mIsGmsConstellationService;\n")
    binder = once(binder, b"            mIsGmsConstellationService = GmsHooks.GMS_CONSTELLATION_SERVICE_INTERFACE_DESCRIPTOR.equals(descriptor);\n")
    result[BINDER] = once(binder, b"""            } else if (mIsGmsConstellationService) {
                GmsHooks.onBeginGmsConstellationServiceCall(code, data);
""")

    # Restore stock local interface lookup and both dump paths, including no cache.
    proxy = cut(once(frame[PROXY], imports), b"    private IInterface mLocalInterface;",
                b"        return null;\n    }\n\n    /** @hide */", b"""    /**
     * Retrieve a local interface - always null in case of a proxy
     */
    public IInterface queryLocalInterface(String descriptor) {
""")
    for async_flag in (b"false", b"true"):
        proxy = once(proxy, b"""        IGmsCompatLib gmcLib = GmsCompatLib.get();
        if (gmcLib != null) {
            if (gmcLib.maybeInterceptBinderProxyDump(this, fd, args, %s)) {
                return;
            }
        }

""" % async_flag)
    if sha256(proxy).hexdigest() != FROZEN_PROXY:
        raise ValueError("BinderProxy differs from frozen source")
    result[PROXY] = proxy
    if digest(result) != OUTPUT:
        raise ValueError(f"Unexpected transformed digest {digest(result)}")
    return result
