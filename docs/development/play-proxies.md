# Narrow Java Binder proxy generation

The host overlay allows subclasses of three generated Java proxy classes. Four GmsCompatLib wrappers need these types to invoke the original implementation via `super`.

| Exact AIDL interface | Consumers |
| --- | --- |
| `android.app.IActivityManager` | GmcActivityManager, GclActivityManager |
| `android.content.pm.IPackageManager` | GclPackageManager |
| `com.android.internal.telephony.ICarrierConfigLoader` | GmcCarrierConfigLoader |

[proxy.py](../../scripts/play-merge/proxy.py) starts from the pinned Lineage generator and compares the full canonical interface name. For these three interfaces it marks the nested Proxy public with an `@hide` comment and sets the constructor to protected. The remote Binder field stays private and transaction constants retain package visibility. Other proxies retain stock generation. The original MediaHTTPConnection source now compiles because its generated parent keeps its private Proxy. This supersedes the broader generator described in the initial wiring audit.

The change affects every Java build of a matching interface, regardless of caller. `@hide` documents an internal API and provides no caller authorization. Binder permission and UID checks must still run in the receiving service. No added permissions, application signing changes, ART exemptions or SELinux changes are part of this transform.

## Host verification

Run [compile.sh](../../scripts/play-merge/compile.sh) with the pinned inputs. To inspect the transform in isolation after owner.py on a disposable copy, use the dry run.

```sh
python3 -I scripts/play-merge/proxy.py "$FROZEN" "$COPY/review" --dry-run
```

Input digest `156c8a9851f69d3e9050c2a1b7160acf1c7922826c0485ea549b3fd0f5c9b454` produces `6fdf9447df3995e497557442817938ac91047f423e704e59bb0d8d80d09082a7`.

The [AIDL check](../../scripts/play-merge/aidl.sh) rebuilds the changed C++ translation unit against frozen host objects. It runs the original and experimental compilers on the three frozen contracts, the real IMediaHTTPConnection and a separate probe.IActivityManager. After removing only the compiler command header it requires the exact expected diff on the three allowed contracts and identical output on both controls. Cross-package subclasses of all three compiled. Negative javac tests confirmed that the media proxy, private remote field and package-only transaction constant remain inaccessible. A separate host javac run also compiled the stock MediaHTTPConnection against its regenerated parent using the Android inline string concatenation setting.

The [library check](../../scripts/play-merge/library.sh) covers the actual wrappers against the staged package manager contract. Full platform API checks, ART linkage, hidden API enforcement, client behaviour and negative Binder authorization tests remain necessary before device use. If a wrapper is removed, remove its corresponding generator exception when no other consumer remains.
