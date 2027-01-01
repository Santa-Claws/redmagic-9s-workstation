# Can an ordinary Store request installations?

**The reviewed Store remains blocked.** Its existing signed manifest requests INSTALL_PACKAGES and lacks REQUEST_INSTALL_PACKAGES. The [APK and update audit](play-update-policy.md) found no such request in the selected splits either. Android treats a privileged permission request and an ordinary installer declaration differently. There is no runtime permission dialog that can add the missing declaration to this APK.

The least invasive future candidate is a vendor-signed build that already declares REQUEST_INSTALL_PACKAGES. Authenticate the original APK and every split, re-review the exact version, signer and ordered lineage, and preserve the platform’s checks. No suitable replacement was obtained. This fixture changes no manifest, package parser, AppOp, system service or product file. It remains separate from the preview.

## Why the donor hook stays off

Paths below are relative to `frameworks/base` in the local source trees.

* In overlay4, `core/java/com/android/internal/pm/pkg/parsing/ParsingPackageUtils.java` calls `addUsesPermissions()` around line 1111 while parsing. Certificate collection is later, including `InstallPackageHelper.java` around 1623–1632 on the frozen install path and `ScanPackageUtils.collectCertificatesLI` on scans. The package name alone cannot authenticate a signer. A cached or already installed version cannot vouch for a new APK.
* The overlay’s `services/core/java/com/android/server/pm/ext/PackageHooksRegistry.java` returns the default parser. The dormant `PlayStoreHooks.ParsingHooks` also asks for deletion and inherits additional behavior. Do not enable it. In the frozen tree `PackageImpl.getRequestedPermissions()` returns the keys of a package-wide mapping. The post-parse `ParsedPackage` interface lacks `addUsesPermission`. A parser-side edit would affect other users of that package and could outlive an identity change via caching.
* A future framework alternative would need a separately reviewed post-verification design covering initial install, updates, boot scans, cached state, owner-only visibility, deletion, UID reuse and revocation. It must fail closed on unknown signers, shared UID, ambiguous membership, multiple users or missing state. A single package-name switch is insufficient. No such alternative is enabled or implemented here.

## Android decisions exercised

The frozen manifest labels REQUEST_INSTALL_PACKAGES as `signature|appop`. Its declaration lets the platform consider the source. The user must approve the source through Android’s own settings. Keep the [ordinary source storage implications](play-installer-safety.md) visible to the user. Approval and confirmation are separate decisions.

| Extracted method | What the fixture checks |
| --- | --- |
| `ComputerEngine.canRequestPackageInstalls` | Actual caller UID, modern target, instant-app exclusion, declaration and missing-request exception |
| `ComputerEngine.isInstallDisabledForPackage` | Local and global unknown-source restrictions and source trust |
| `AppOpsService.getPackageTrustedToInstallApps` | Only an allowed operation maps to trusted |
| `PackageInstallerSession.computeUserActionRequirement` | Fresh ordinary installs and updates require user action with no privilege or silent-update authority. A competing update owner produces a distinct reminder. |

The frozen and overlay4 confirmation methods match byte for byte. The fixture adds a conservative veto before considering any session ready for confirmation. It requires a reviewed Store identity, a non-shared ordinary Owner UID, a present source policy, explicit USER_ACTION_REQUIRED, a fresh session without preapproval and a standard confirmation result. It excludes nonzero install flags in the synthetic model. Real Android adds flags internally, so this last predicate is not a production flag policy.

A future integration must bind the verified identity to the current package snapshot, user, UID and original session owner, reject transfers or ambiguous attribution, and recheck revocation before confirmation. Require per-package confirmation for each fresh session, including children. Preserve Android’s session ownership, signature, source, user restriction and cancellation checks. Only forward the trusted system confirmation for the correct session through the [separate prompt checks](play-prompts.md). Never reuse approval from an earlier transaction. A result requiring user action is evidence that Android wants to prompt, never evidence of acceptance. The separate Core and Store update restrictions still apply.

## Reproduce

Run from the public repository with the frozen Lineage checkout and overlay4 tree. The Python harness pins seven source files, extracts the four complete Java methods and runs them in a temporary directory with the frozen JDK 21 source launcher, one active processor and a 96 MiB heap ceiling.

```sh
python3 -IB scripts/play-merge/installer-request/test.py "$FROZEN" "$TREE"
```

**38 host checks passed.** The reviewed manifest shape failed even under simulated source approval. A hypothetical declaration exercised both positive confirmation paths. Other cases covered wrong package, signer, lineage, version, user, shared or system identity, missing verification, UID mismatch, disabled source policy, revocation, restrictions, ownership reminders, prior consent and unarchive.

Android objects, signing evidence, source modes and manifest sets are test doubles. The synthetic positive case keeps the identity constant to isolate the declaration check. It does not represent a second real APK. This test does not verify signatures, mutate permissions, show UI, commit sessions, test real AppOps or establish that Store requests the required parameters. Actual prompt delivery, cancellation, ownership changes and revocation during an ongoing session remain untested.

The [finalization test](play-request-declaration.md) now uses Lineage’s compiled package class and a separate ordinary publisher as a control. It also checks effects on unarchive prompts and installer storage.
