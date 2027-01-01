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
* The package files are read-only data outside the classpath. The runner compiles OwnerSnapshot and OwnerBind against the frozen Lineage platform. Four of eight Android 16 tests exercise the snapshot with actual ApkLiteParseUtils and ParsingPackageUtils output, Android SigningInfo, PackageSetting and PackageInfoUtils. There is no application class loading, package installation, device access or network access in the Android host process.
* The host constructs SigningDetails from those verified certificates. It leaves certificate collection off inside the manifest parser because the Android native signature verifier cannot run on the host JDK. The test does not simulate proof-of-rotation capabilities or platform trust. Robolectric uses legacy resource handling. This limits what the test can say about resource-dependent flags, feature availability and parser warnings.
* Distinct UID assignments, installed user state and ARM64 ABI selection are supplied by the fixture. Negative controls change the installed, bound or loaded metadata independently. They include unexpected processes, sibling packages, wrong users, missing or duplicate splits, path changes, stopped, hidden, privileged and debug apps, stale versions, alternate signer histories and inconsistent current signatures.

## Process startup

On this revision, ActivityManagerService passes startup information to bindApplication (services/core/java/com/android/server/am/ActivityManagerService.java lines 4821–4850 under frameworks/base). ActivityThread gets the LoadedApk, creates an app context and starts the Application (core/java/android/app/ActivityThread.java lines 7935, 8008 and 8091). We can check the bound and loaded metadata at the last step. App code may already have run, for example during AppComponentFactory construction in LoadedApk.java lines 296–306.

Two more tests exercise real AppBindData with a simulated IPackageManager. An eligible process must be in Owner, at its initial bind, with consistent package, UID, process and split metadata. Backup, SDK sandbox, debug, profiling, persistent-app, tracking and instrumentation launches are refused. The Core process named with a persistent suffix does not require the persistent app flag.

The simulated lookups require a matching UID name, a singleton package list and a PackageInfo from GET_SIGNING_CERTIFICATES. Missing data, inconsistent identity, shared ownership or failed lookups stop the comparison. Android can filter package visibility. A single answer alone cannot establish exclusive ownership.

A separate temporary javac build inserts one OwnerBind.review call before makeApplicationInner. Bytecode inspection confirms the result is discarded and all 33 sibling classes match the original Soong shard byte for byte. The changed ActivityThread is deleted before running the host tests. Neither the real process wrapper nor package-manager IPC was executed on the phone.

## Binder replay and cold starts

The final two tests force Android 16's generated IPackageManager proxy through a host Binder with three synthetic transactions. The receiver checks request order, UID, name, query flags and user. The bind ApplicationInfo crosses a separate typed Parcel. A normal PackageInfo reply preserves split metadata and signer history. A shared UID name, suspended or stopped current package, truncated signing history and a marshalled SecurityException all result in rejection. This tests Android's generated client and parcelable code. Robolectric supplies the Binder and Parcel runtime. It does not run system_server, the kernel Binder driver or actual visibility filtering.

A legitimate cold start can carry an earlier stopped snapshot. In the frozen tree, Settings.java lines 1174–1177 mark new installs stopped and never launched. TaskFragment.java line 1708 notifies PackageManagerService.java lines 4820–4838 to clear the stopped state. ActivityTaskManagerService.java lines 5826–5830 forwards the activity's existing ApplicationInfo. ProcessList.java lines 3438–3476 consult its stopped bit for first-launch or force-stop accounting. ActivityManagerService.java lines 4768 and 4830 pass the process snapshot into an ordinary bind.

The [disposable first-start probe](../../scripts/play-merge/sdk-first-start/) measured the stopped flag on a RedMagic running LineageOS 23.2, SDK 36. After initial install and after force-stop, both Application and Activity reported loaded=true and pm=false. Warm Activity reuse retained that result. An ordinary process kill without force-stop followed by a cold launch produced false for both flags at both stages. This measured LoadedApk via the application context and two potentially cached SDK lookup paths in one synthetic app. Raw AppBindData and fresh Binder traffic were outside the probe.

The host replay generates both states through PackageInfoUtils for each historical package, once for first launch and once after a prior launch. Before the fix, two stopped launch snapshots failed before any lookup despite a running PM result being available. A control clearing only the historical stopped bit restored acceptance after three calls.

The local comparison now requires the bound and loaded stopped bits to agree. Both clear and both set proceed to the three PM checks. Either disagreement stops before the first transaction. A current stopped response always fails. The replay covers all eight combinations, keeps the original snapshots intact, and rejects missing replies, transaction denials, suspension and missing signatures even after matching historical stopped flags. The package-private signingFor helper compares the selected signer lineage alone. It cannot establish process identity or authorize startup.

## Integration boundary

The [server-side test](play-sdk-bound-server.md) now compares the process, UID, package set and explicit user state independently in a disposable build. A client can fabricate local objects. These checks cannot establish remote Binder caller trust, verify files on its own or protect against replacements between checks. Reject restricted backup, sandbox and instrumentation launches before consuming any metadata. Require separate program and policy review before adding process roles or split sets. This English fixture intentionally accepts only the recorded filenames.

The [disabled startup comparison](play-sdk-entry.md) still uses its disposable test identity. No real package name was enabled in it. Sign-in, the Store installer, upgrade compatibility and Android boot remain outside these tests.
