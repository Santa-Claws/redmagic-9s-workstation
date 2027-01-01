# Android 16 server compilation with the disabled 1011 framework

The original server still compiles against the new framework. Its bytecode creates a media projection helper in the fixed `com.google.android.gms.persistent` process. The retained constant gets inlined, so compilation misses a potential process mismatch for newer Core. The [earlier server check](play-services-server.md) documents the two manifest layouts and why a process-local waiter could hang.

The [offline replay](../../scripts/play-merge/services-bundle-server/test.py) uses the complete 885-class output from the [framework build](../../scripts/play-merge/services-bundle/test.py). Supply its private run name in `RUN`. The lab also needs the original joint7 overlay, frozen JDK and stock Soong output in the usual sibling `sources/lineage-23.2/out` directory.

```sh
: "${LAB:?set LAB to the private lab path}"
BUILD="$LAB/companion-lab/services-bundle/${RUN:?set RUN to the framework check directory name}/build"
python3 -IB scripts/play-merge/services-bundle-server/test.py "$LAB" "$BUILD"
```

The printed directory name belongs under `$LAB/companion-lab/services-bundle-server`. Its `server/` contains the adapted classes for additional host checks. Keep `control/` separate. Neither output belongs in a system image.

## Results

* Two independent framework inputs produced identical server results. A historical 1009 framework input failed verification before compilation.
* Each clean compilation covered the same 37 Java sources as [sdk-joint](play-sdk-joint.md) and emitted 168 classes. Adding frozen Kotlin and R8 annotation metadata resolved the 19 enum warnings with identical class bytes. The replay treats warnings as errors and disables annotation processing.
* The compiler loaded 139 classes from the joined framework for the adapted server. The control loaded 140 including the legacy projection service. No recorded stock JAR class overlapped a joined framework or server output. Stock jars still supply dependencies outside these slices.
* Only `GmsCoreHooks.java` changed. Its outer class retains identical disassembled instructions. Its parsing hook returns null from `addServices` and leaves the version-based process prediction private and unused. Both package registry methods return their defaults. The three terminal framework eligibility checks return false. The adapted server aggregate is `f47c6940ec55ff099229496b83305ab309ec52caf7cba6eb3463cb2a6e73a2d1` using the joint verifier.

This validates compilation and selected bytecode properties. It excludes SystemServer registration, server DEX, startup, real projection, notification delivery and authorization. Keep activation blocked until the caller process and consent behavior are verified on an isolated system.
