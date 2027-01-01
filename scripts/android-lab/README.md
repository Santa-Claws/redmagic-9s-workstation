# Android 16 host tests

The [Play transport fixture](../../docs/development/play-sdk-transport-state.md) exercises compiled framework collaborators against the Android 16 classes shipped with the frozen Lineage tree. The harness uses [Robolectric 4.17](https://github.com/robolectric/robolectric/blob/robolectric-4.17/robolectric/src/main/java/org/robolectric/plugins/DefaultSdkProvider.java) and a Linux machine with the Arch filesystem layout, Python 3.11+, curl, Bubblewrap and unprivileged user namespaces. It needs neither an Android emulator image nor a connected phone.

## Preparation

Choose two separate private directories outside the checkout and frozen tree. The fetch command alone uses the network. It verifies each archive against the checked-in SHA-256 lock and refuses to overwrite another file. Existing verified files are reused. Set FROZEN to the trusted read-only Lineage source snapshot.

```sh
umask 077
mkdir -m700 "$HOST_DEPS" "$SCRATCH"
python3 -IB scripts/android-lab/artifacts.py fetch "$HOST_DEPS"
python3 -IB scripts/android-lab/test.py "$FROZEN" "$HOST_DEPS" "$SCRATCH"
```

The 30 dependencies occupy about 42 MiB. They come from [Maven Central](https://repo.maven.apache.org/maven2/org/robolectric/robolectric/4.17/) and [Google Maven](https://maven.google.com/). Initial pins used two HTTPS downloads per artifact. Central artifacts matched another Central endpoint or its Google mirror. AndroidX archives matched two paths on Google’s own distribution host. Digests establish reproducibility after review. They do not attest publisher identity or absence of malicious code. This is a deliberately small host classpath. It omits the runtime Maven downloader and native graphics distribution. It extracts only classes.jar from the two AndroidX archives.

## Test boundaries

* Python prepares fixtures on the host. Use reviewed code and a trusted frozen JDK 21. The module export for Robolectric’s file descriptor handling applies only to that test JVM.
* Compilation and JUnit run in a fresh user, PID, IPC, network and UTS namespace with a cleared environment. The read-only inputs are /usr, the frozen JDK, one checked android-all archive, the verified classpath and the prepared fixture. The guest has a temporary home and no host USB or ADB mount. Never put credentials in these inputs.
* The optional [package cluster test](../../docs/development/play-sdk-bound-state.md) binds each verified APK read-only under /candidate, outside the classpath. Callers verify contents before using this option. The host checks private file modes, filenames and links. Thirteen invalid inputs are covered. No package data is mounted by default.
* The [offline configuration](https://robolectric.org/configuring/) selects API 36, the local non-preinstrumented Android archive and legacy graphics. The smoke test checks the environment, network interfaces, Parcel round trip and 120 invalid cache cases.
* Robolectric substitutes parts of Android, including native Parcel operations. Use it to exercise Java control flow, data handling and callbacks. Kernel Binder bytes, VPN enforcement, package installation, SELinux and real user interaction still need separate device checks.

To remove the harness data, discard only the dependency cache dedicated to these tests. No host service, phone component or global SDK state is installed.
