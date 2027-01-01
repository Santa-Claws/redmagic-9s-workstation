# Offline Binder role fixture

This is a standalone Android API 36 test. It uses three test-only APKs, distinct ordinary UIDs and synchronous AIDL calls. No app requests Internet, storage, contacts, root or system permissions. Only the runner requests the test signature permission. Package visibility declarations name the other two fixtures. The services run only while bound. The runner targets itself and reports a single aggregate result without dumping package lists, UIDs or device logs.

* `org.redmagicworkstation.fixture.gate` declares the signature permission and hosts the policy check from [Role.kt.in](../Role.kt.in). The build relocates the Kotlin package and replaces only the platform eligibility predicate with [Eligibility.kt](Eligibility.kt). Binder identity and package manager lookups run on Android.
* `org.redmagicworkstation.fixture.runner` binds both peers and checks matching signatures, distinct UIDs and remote handles. It tries direct calls, mismatched package claims and forwarding. It then disables the synthetic eligibility flag and tests the retained handle before and after restoration.
* `org.redmagicworkstation.fixture.relay` receives the forwarded gate handle without its own binding. It must succeed as an ordinary client under its own identity and fail when claiming the runner identity, requesting restricted access or changing eligibility. The gate counts successful restricted operations so that rejected calls must also leave state unchanged.

The fixture uses its own narrow AIDL interfaces. A pass does not establish production package eligibility, shared UID behavior, production RPC coverage, asynchronous callbacks, provider startup, SELinux policy compatibility or installation safety.

## Build

Run from the project root with the frozen platform source tree, matching Lineage output and a new external path. The build uses local SDK 36, JDK 21, Kotlin, host Android build tools, OpenSSL and zip. It does not contact a device or fetch dependencies.

```bash
scripts/play-merge/fixture/build.sh "$FROZEN" "$OUT" "$FIXTURE_DIR"
cd "$FIXTURE_DIR"
sha256sum -c SHA256SUMS
```

The build creates a private directory and a single disposable signing key there. It removes the key on ordinary exit and verifies all three APKs share the same signer. Never combine different builds or use a platform key. Discard the external output directory after testing, including any private key left by an interrupted build.

## Run on a disposable API 36 Android target

Use an isolated, unlocked test installation with only user 0 and no existing fixture packages. Select the intended device using `ANDROID_SERIAL`. Stop on any installation error. Do not replace an existing app or grant additional permissions.

```bash
adb -s "${ANDROID_SERIAL:?}" install --user 0 -R -t gate.apk
adb -s "$ANDROID_SERIAL" install --user 0 -R -t relay.apk
adb -s "$ANDROID_SERIAL" install --user 0 -R -t runner.apk
adb -s "$ANDROID_SERIAL" shell am instrument --user 0 -w -r org.redmagicworkstation.fixture.runner/org.redmagicworkstation.fixture.Runner
```

Require both `INSTRUMENTATION_RESULT: fixture=PASS` and `INSTRUMENTATION_CODE: -1`. Treat timeouts, missing results and crashes as incomplete runs. A controlled failure reports the stage and exception class. No screen interaction should be needed.

## Remove

After success or failure, uninstall only the packages installed in this test. Remove the permission owner last. Uninstall clears the disposable state and permits a fresh build with another signer.

```bash
adb -s "${ANDROID_SERIAL:?}" uninstall org.redmagicworkstation.fixture.runner
adb -s "$ANDROID_SERIAL" uninstall org.redmagicworkstation.fixture.relay
adb -s "$ANDROID_SERIAL" uninstall org.redmagicworkstation.fixture.gate
```

## Recorded result

On the RedMagic 9S Pro running LineageOS 23.2 API 36, all installed fixture APKs matched their host hashes. The runner returned `fixture=PASS` and instrumentation code `-1`. The relay could call the client operation under its own identity. It could not borrow restricted access using the runner's handle. A retained handle stopped working for restricted calls when eligibility changed, then worked again after restoration. All three packages and the test permission were absent after cleanup. SELinux was enforcing. No Google packages or platform modifications were part of the run.
