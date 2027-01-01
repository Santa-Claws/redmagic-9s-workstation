# Store installer consent across package changes

**Blocked for the reviewed Store 85312740.** Its signed manifest lacks `REQUEST_INSTALL_PACKAGES`. Owner approval cannot supply the declaration. The [installer request fixture](play-installer-request.md) checks the actual platform decision even under simulated source approval. A supported path would need a separately authenticated publisher build declaring the ordinary request and a new compatibility review. The independent [update policy](play-update-policy.md) still applies to Core and Store.

This is a host experiment. It changes no manifests, app operations, permissions or framework code. It never adds an installation or deletion capability. There are three distinct choices to preserve for any future integration. Owner opt-in would permit considering a reviewed source. Android's unknown-source control would remain separate. Each proposed package install or update would still require fresh system confirmation.

## Where trust becomes available

References below point to the frozen Lineage 23.2 sources under `frameworks/base/services/core/java/com/android/server/pm/` unless qualified.

1. **Parsing**. The overlay4 hook in `frameworks/base/core/java/com/android/internal/pm/pkg/parsing/ParsingPackageUtils.java` around line 1111 runs before an authenticated final installed identity exists. Leave permission injection disabled. At the later authenticated point Android has already parsed the manifest. No supported per-user request-only switch was identified.
2. **New install**. `PackageInstallerSession.java` lines 1778–1797, 4465–4547 and 5064 onward collect certificates for added APKs, reject duplicate splits and check package, version and signing consistency. Lines 4612–4613 and 4716–4730 show why inherited or removal-only flows need separate consideration. Added files alone cannot establish an exact final set. Exclude such flows, archives, staged installs, rollbacks, incremental delivery and ambiguous sessions from review.
3. **Replacement**. `InstallPackageHelper.java` lines 1268–1408 and 1622–1633 prepare, scan, reconcile and commit. Signing details can come from the request or fresh parsing. `ReconcilePackageUtils.java` lines 153–185 handles platform upgrade key sets and signature checks. Platform acceptance alone cannot prove the exact reviewed signer history or binary set. Discard previous opt-in even for a same-version replacement. `../appop/AppOpsService.java` lines 1088–1143 and 1456–1465 distinguish removal from replacement and refresh attribution data. Do not assume source approval resets on replace.
4. **Publication**. See `InstallPackageHelper.java` lines 454–458, 651, 1387–1408, 2533 and 2811 for package state publication and permission callbacks. Treat successful postcommit as the earliest review opportunity. Snapshot committed state under the appropriate locks, verify installed files independently outside the locks, then recheck generation, package, users and UID before accepting the evidence and again at each decision. Installation callbacks do not confer consent. Lines 658–764 show that `installExistingPackageAsUser` can activate code for another user independently. Invalidate on user association changes.
5. **Boot**. `InstallPackageHelper.java` lines 4064–4165 and 4503–4517 cover initialization and scanning. `ScanPackageUtils.java` lines 1026–1069 can reuse stored signing details for unchanged paths and timestamps under certain conditions. Wait for Owner unlock and fresh verification. `PackageInstallerService.java` lines 387 and 563–616 and `PackageInstallerSession.java` lines 2796–2834 restore sessions, link children and conditionally revalidate staged work. Never treat restored work as fresh approval.
6. **Revocation**. Drop pending choices on source withdrawal, uninstall, clear-data, archive or identity ambiguity. See `DeletePackageHelper.java` lines 567–579 and `RemovePackageHelper.java` lines 386–421 for uninstall. `../StorageManagerService.java` lines 4576–4582 and 4984–5005 describe installer storage implications and UID termination on source withdrawal. Killing a process does not prove cancellation. `PackageInstallerSession.java` lines 1117–1142, 2884–2896, 4134–4146 and 5463–5490 distinguish manual acceptance from rejection and cleanup. Any future implementation needs stale-result rejection and proof that pending parent and child sessions cannot continue after revocation. Already committed installs need separate handling.

## Android source controls

`packages/apps/Settings/src/com/android/settings/applications/AppStateInstallAppsBridge.java` lines 93–120 can surface a nondefault AppOp. `appinfo/ExternalSourcesDetails.java` lines 123–127 sets the source mode. Visibility proves neither a declaration nor eligibility. `ComputerEngine.java` lines 3937–3989 checks caller, declaration and restrictions. `../appop/AppOpsService.java` lines 1218–1227 checks allowed mode. `frameworks/base/packages/PackageInstaller/src/com/android/packageinstaller/v2/model/InstallRepository.kt` lines 272–285, 538–545 and 974–1016 cover source and user-action checks. Preserve all of them. Overlay4 also independently restricts non-Shell Core and Store installations in `PackageInstallerSession.java` around line 4905.

## Reproduce offline

From the repository root, run the first command for synthetic tests. The second additionally checks the previously verified [historical catalog](play-config.md#offline-verification-of-the-1009-candidates) in a private directory.

```sh
python3 -IB scripts/play-merge/installer-lifecycle/test.py
python3 -IB scripts/play-merge/installer-lifecycle/test.py --catalog "$PRIVATE_CATALOG"
```

Both passed. Three review paths end blocked even with explicit opt-in. Ten invalidations, four rejected choices, twenty evidence mutations at two stages and a changed ordinary UID were exercised. The optional signed snapshot matched seven catalog entries for the reviewed selection and rejected six inventory mutations. The file-set pin hashes sorted compact JSON triples of catalog filename, byte count and SHA-256. An installed-file verifier would need to map Android's renamed splits to authenticated entries.

The model consumes synthetic evidence for one ordinary private Owner UID, exact current signer and ordered history, version, inventory, completed reconciliation, unlocked Owner and fresh verification. Its epoch is an in-memory test marker. No stage authorizes installation. The catalog check reads no APKs. Neither check validates installed bytes, monitors lifecycle events, tests a race, persists choices, proves session cancellation or establishes current release suitability. No phone testing was performed.

## Android 16 package publication replay

The separate [snapshot trial](../../scripts/play-merge/installer-lifecycle/snapshot.py) answers whether the [source observer](play-installer-source.md) can detect package lifecycle changes using the identity of a committed Computer. Use the frozen Lineage 23.2 root, existing offline Android lab cache and a separate private scratch directory.

```sh
mkdir -m 700 "$scratch"
python3 -IB scripts/play-merge/installer-lifecycle/snapshot.py "$frozen" "$cache" "$scratch"
```

Six Robolectric tests passed twice. The replay compiles pinned frozen Java from `frameworks/base/services/core/java/com/android/server/`. It uses complete watched map, observer and snapshot cache implementations relocated to a fixture namespace. It extracts the package-map writes from `pm/InstallPackageHelper.java` lines 582 and 587 and `pm/RemovePackageHelper.java` lines 166–167. It exercises the registration, watcher, version counter, cache lookup, locking and rebuild logic of `pm/PackageManagerService.java` lines 634–636, 1043–1048, 1081, 1130–1141, 1169–1240, 1255–1260 and 1815–1817. The version and usage methods come from `pm/ComputerEngine.java` lines 485–503. Tests use the exact `OwnerInstallReview.same` comparison with fixed policy and an immutable synthetic package tuple.

* Install, replacement, removal and uninstall followed by reinstall with the same name, UID, version and signer produced distinct publications. Even putting the identical object back invalidated the prior view. The test never needed to observe the intermediate absence.
* A new Computer with an equal version failed comparison. An unrelated package write invalidated the global publication too. The real adapter must tolerate conservative retries and keep caller, file, visibility and [AppOps freshness](play-installer-revocation.md) checks separate.
* A lock holder requesting the ordinary live variant received a live view. The fixture adapter refused review while holding the package lock. Outside it the fixture calls the committed variant used by the platform's snapshot API. The boolean overload is deprecated and reserved for that API. No new production caller was added.
* A reader waiting for the writer's package lock rebuilt using the latest pending version after two writes. A temporary negative control omitting the final version read inside that lock failed this test. Removing service watcher registration failed five tests.

**A comparison can still match the last publication while another thread writes.** A test-only observer paused dispatch after the map entry disappeared and before the service watcher incremented the pending version. Another thread obtained the previous cached Computer and the review matched. After dispatch completed the review failed. The pause isolates this ordering at the map boundary. Actual install and removal paths also update Settings and other watched state that may invalidate earlier. This test cannot establish a live installer race.

The fixture substitutes service initialization, immutable package values, a package-only snapshot, the live view and fixed policy. It excludes package parsing, per-user Settings-only updates, archive or clear-data handling, session execution, Binder, real callers and actual grants. A final observation cannot reserve future eligibility. Keep the review advisory and retain independent lifecycle cancellation and user confirmation requirements.
