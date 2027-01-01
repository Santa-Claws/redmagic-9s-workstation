# Where Android finalizes installer declarations

**The reviewed Store cannot be limited to ordinary install prompts by adding a package declaration.** We found a point after reconciliation and before package finalization. The resulting permission set belongs to the entire package. Android also uses it outside the install prompt. An experiment with the compiled Lineage package implementation reproduced that dependency. Keep the preview disabled.

## What the host ran

The [fixture](../../scripts/play-merge/request-declaration/test.py) runs the existing compiled Lineage `PackageImpl.forTesting`, `hideAsParsed`, `hideAsFinal`, `SigningDetails` and split getters directly under JDK 21. A temporary host classpath supplies a placeholder volume UUID and data directory to avoid initializing Android storage services. The harness extracts the actual UID and finalization statements and selected frozen service decisions into temporary Java source. Framework, source and donor checks abort on drift.

| Input | Host result |
|---|---|
| Separate synthetic publisher with its own ordinary request | 21 checks passed. An allowed AppOp and no restrictions let its source query succeed. The extracted unarchive branch reached the confirmation callback even for default, ignored and errored source modes. |
| Historical Store 85312740, target SDK 37 | 40 checks passed. The reviewed seven-file inventory, target, signer history and manifest projection survived finalization. Neither the ordinary source query nor the unarchive declaration check succeeded, including with simulated source approval. |
| Both cases | In the isolated storage decision branch, an allowed source AppOp alone selected installer storage for the UID. The fixture denied privileged install permission throughout. |

The archive test starts after Android's caller, visibility, archived-target and responsible-installer checks. Its callback only records that confirmation would be requested. No install, unarchive or confirmation occurs. The storage test assumes earlier mount decisions did not apply. It does not measure actual file access. The synthetic allowed mode for the Store is a negative test and establishes nothing about whether a user can set that mode on a phone.

## Reproduce

Run from the repository root with the frozen checkout, reviewed overlay5 tree and trusted original non-DEX Soong jar. The fixture pins the entire existing jar. A different build needs an independent comparison before any pin change. The second command also needs the [private authenticated catalog and tools](play-installer-committed.md). Use a private temporary filesystem with about 200 MiB free.

```sh
FRAMEWORK_JAR="$OUT/soong/.intermediates/frameworks/base/framework-minus-apex/android_common/jarjar/framework.jar"
python3 -IB scripts/play-merge/request-declaration/test.py "$FROZEN" "$TREE" "$FRAMEWORK_JAR"
python3 -IB scripts/play-merge/request-declaration/test.py "$FROZEN" "$TREE" "$FRAMEWORK_JAR" \
  --catalog "$PRIVATE_CATALOG" --tools "$HOST_BIN" --jar "$APKSIGNER_JAR"
```

The second run checks the pinned historical signed index and AAPT2 evidence, recopies and rehashes each file, then verifies API 36 v3 signatures, source stamps and the ordered history with ApkVerifier. The fixture builds the real Android package type from a projection of the two relevant manifest names and actual signer DER. It rechecks every finalized split ID against the reviewed hash. It does not execute APK code or invoke the full Android manifest parser. Publication, PackageSetting, caller identity, source mode, grants, external policy and user restrictions are simulated. There is no PM write, permission mutation of the Store, or product hook.

## Why the temporal boundary is insufficient

All source paths are under `frameworks/base`.

1. In overlay5, `services/core/java/com/android/server/pm/ext/PlayStoreHooks.java` adds both install and delete requests during parsing. Its registry returns the default parser here. [The parser runs before certificate authentication](play-installer-request.md). Frozen `core/java/com/android/internal/pm/pkg/parsing/ParsingPackageUtils.java` lines 3211–3236 also processes compatibility and split permissions during parsing. These mechanisms cannot express a fresh Owner choice tied to an individual session.
2. In frozen `services/core/java/com/android/server/pm/InstallPackageHelper.java`, review the reconciliation and commit sequence at 1370–1408, 2533 and 4154–4165. Inside `commitReconciledScanResultLocked` the app ID is available at 428 and `hideAsFinal` follows at 429. The reconciled signing details are written to the setting around 454, followed by `commitPackageSettings` and the permission callback at 651. The ordinary install callback follows at 2811. At the earlier boundary the setting is still being committed. Boot may reuse cached signing details through `ScanPackageUtils.java` 1026–1069. Reconciliation alone cannot prove fresh hashes for the exact files or a current user choice.
3. The compiled `ParsedPackage` surface offers neither ordinary nor implicit permission addition. `core/java/com/android/internal/pm/parsing/pkg/PackageImpl.java` 720–726, 1267–1269 and 2799–2858 show a shared mapping backing requested names. Finalization wraps it as unmodifiable. There is no per-session or per-user declaration field. The fixture checks that the candidate reaches the final object with its original declaration projection unchanged.
4. The manifest defines `REQUEST_INSTALL_PACKAGES` as `signature|appop` at `core/res/AndroidManifest.xml` 6396–6404. The extracted `ComputerEngine.java` 3937–3989 checks declaration and source eligibility separately. `PackageArchiver.java` 827–844 also consumes the declaration to request unarchive confirmation without consulting source mode. `StorageManagerService.java` 4573–4590 consumes allowed source mode at UID scope. A signer pin cannot narrow those independent effects.

For ordinary distribution, the clean next input is a publisher-authenticated release with its own request, followed by review of these side effects and [update constraints](play-update-policy.md). If only the regular install prompt may be reachable, even a natively declared source needs a broader design review. Keep stock source approval, caller attribution, user restrictions and [fresh per-session confirmation](play-prompts.md). The host tests provide no route to install from the current Store.

A [session ownership and transfer check](play-ordinary-path.md) also ruled out handing an existing Store transaction to a separate ordinary installer.

See [installer storage and visibility](play-installer-storage.md) for the effects of a potential source approval beyond a package installation.
