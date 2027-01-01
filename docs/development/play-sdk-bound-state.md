# Android 16 package identity on a clean Owner installation

**Host-only result.** Android 16 parsed all 19 files in the reviewed [split plan](play-sdk-split-plan.md). With fresh, distinct package settings the [snapshot comparison](../../scripts/play-merge/sdk-bound-state/) accepted both main processes and the declared persistent Core process. It refused a retained shared identity even with the same files, UID and signing history.

| Historical package | Version | Splits plus base | Certificate history | Parsed declaration | Fresh PackageInfo.sharedUserId |
| --- | ---: | ---: | ---: | --- | --- |
| Google Play services | 263234035 | 11 + 1 | 3 | com.google.uid.shared, leaving | null |
| Play Store | 85312740 | 6 + 1 | 2 | none | null |

PackageInfoUtils.generate in the Android 16 package manager clears the legacy shared fields when PackageSetting.hasSharedUser() is false. Assigning a shared user in the model preserves the legacy name for Core. This is why searching a manifest for sharedUserId alone cannot tell us whether two installed packages share app data. See the [fresh and retained lifecycle checks](play-gsf-first.md) for the earlier install decision.

The Store still lacks REQUEST_INSTALL_PACKAGES in the parsed permission set. Both target SDK 37. Their identities can match while [our release policy](../../scripts/play-merge/sdk-release-policy/) refuses them. The comparison grants no permissions and authorizes neither installation nor a compatibility hook.

## Reproduce

Use the inputs from the split plan, the [offline Android 16 host](../../scripts/android-lab/) and an empty private directory outside the checkout. Allow approximately 350 MiB of additional temporary space. The run stages only the reviewed catalog artifacts and removes its copy on normal exit.

```sh
python3 -IB scripts/play-merge/sdk-bound-state/test.py \
    "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" "$CATALOG" "$HOST_DEPS" "$SCRATCH"
```

* The runner verifies the copied historical signed catalog, every selected APK digest, v3 signature at SDK 36, signer rotation, stamp and split roles. The frozen Lineage apksigner also supplies public DER certificates from each verified base. Their ordered SHA-256 digests must match the independent pins.
* The package files are read-only data outside the classpath. The runner compiles OwnerSnapshot and OwnerBind against the frozen Lineage platform. Four of six Android 16 tests exercise the snapshot with actual ApkLiteParseUtils and ParsingPackageUtils output, Android SigningInfo, PackageSetting and PackageInfoUtils. There is no application class loading, package installation, device access or network access in the Android host process.
* The host constructs SigningDetails from those verified certificates. It leaves certificate collection off inside the manifest parser because the Android native signature verifier cannot run on the host JDK. The test does not simulate proof-of-rotation capabilities or platform trust. Robolectric uses legacy resource handling. This limits what the test can say about resource-dependent flags, feature availability and parser warnings.
* Distinct UID assignments, installed user state and ARM64 ABI selection are supplied by the fixture. Negative controls change the installed, bound or loaded metadata independently. They include unexpected processes, sibling packages, wrong users, missing or duplicate splits, path changes, stopped, hidden, privileged and debug apps, stale versions, alternate signer histories and inconsistent current signatures.

## Process startup

On this revision, ActivityManagerService passes startup information to bindApplication (services/core/java/com/android/server/am/ActivityManagerService.java lines 4821–4850 under frameworks/base). ActivityThread gets the LoadedApk, creates an app context and starts the Application (core/java/android/app/ActivityThread.java lines 7935, 8008 and 8091). We can check the bound and loaded metadata at the last step. App code may already have run, for example during AppComponentFactory construction in LoadedApk.java lines 296–306.

Two more tests exercise real AppBindData with a simulated IPackageManager. An eligible process must be in Owner, at its initial bind, with consistent package, UID, process and split metadata. Backup, SDK sandbox, debug, profiling, persistent-app, tracking and instrumentation launches are refused. The Core process named with a persistent suffix does not require the persistent app flag.

The simulated lookups require a matching UID name, a singleton package list and a PackageInfo from GET_SIGNING_CERTIFICATES. Missing data, stale state, shared identity or failed lookups stop the comparison. Android can filter package visibility. A single answer alone cannot establish exclusive ownership.

A separate temporary javac build inserts one OwnerBind.review call before makeApplicationInner. Bytecode inspection confirms the result is discarded and all 33 sibling classes match the original Soong shard byte for byte. The changed ActivityThread is deleted before running the host tests. Neither the real process wrapper nor package-manager IPC was executed on the phone.

## Integration boundary

For a future framework experiment obtain the process, UID, package set and user state independently from the system. A client can fabricate local objects. These checks cannot establish remote Binder caller trust, verify files on its own or protect against replacements between checks. Reject restricted backup, sandbox and instrumentation launches before consuming any metadata. Require separate program and policy review before adding process roles or split sets. This English fixture intentionally accepts only the recorded filenames.

The [disabled startup comparison](play-sdk-entry.md) still uses its disposable test identity. No real package name was enabled in it. Sign-in, the Store installer, upgrade compatibility and Android boot remain outside these tests.
