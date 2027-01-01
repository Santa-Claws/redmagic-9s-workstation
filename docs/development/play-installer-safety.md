# Installer boundaries in the disabled Play review

Scope is the pinned Lineage framework with the compatibility runtime disabled and no bundled Google apps. These are host source checks. Installed policy, package visibility, consent screens, storage access and updates still need device tests.

## What changes

`scripts/play-merge/installer_safety.py` checks individual SHA-256 pins and returns a modified review map. Run its standalone check against a fresh pre-stage review using `python3 -I -B scripts/play-merge/installer_safety.py "$FROZEN" "$REVIEW" --dry-run`. Reapplying the pass fails by design.

| Path under frameworks/base | Decision |
| --- | --- |
| packages/PackageInstaller/Android.bp | Restore system_current SDK compilation. Only the build file appears in this part of the reviewed delta. Platform signing and privileged status already belong to stock PackageInstaller. |
| services/core/java/com/android/server/pm/ComputerEngine.java | Restore standard cross-user shared-library checks even for privileged installers. Restore normal provider resolution and enumeration. |
| services/core/java/com/android/server/SystemConfig.java | Remove both donor feature advertisements, including the MATCH_ANY_USER installer exception. |
| services/core/java/com/android/server/StorageManagerService.java | Restore the stock installer mount decision for the disabled build. See storage tradeoff below. |
| core/java/android/content/pm/PackageInstaller.java | Require active compatibility and Store identity for parameter adjustment, status wrapping and both abandonment hooks. Remove the automatic USER_ACTION_NOT_REQUIRED request from SessionParams. Preserve parcel layout. |

Host tests checked that the input remained unchanged, only those five files changed, all four restores exactly matched frozen bytes, and four hooks gained the additional check. All five edited-input mutations, four altered frozen files and a repeat application were rejected individually.

## What the permission checks mean

* The frozen core manifest declares INSTALL_PACKAGES as signature or privileged. REQUEST_INSTALL_PACKAGES uses signature or app-op protection. A declared request alone cannot grant silent installation. ComputerEngine.canRequestPackageInstalls checks caller UID, declaration and eligibility. Its isInstallDisabledForPackage checks user restrictions and external source policy. AppOpsService.getPackageTrustedToInstallApps maps only MODE_ALLOWED to USER_TRUSTED.
* PackageManagerService.findPackage and PrivilegedInstallerHelper.updateListOfBusyPackages enforce INSTALL_PACKAGES. The former compares caller-supplied digests to package signing details for a lookup. It does not replace platform signing checks. Keep the guarded IPC surface for now. ContextImpl selects GmcPackageManager only when GmsCompat.isEnabled() succeeds. Its synthetic installer information stays out of standard application queries in the disabled path.
* The staged PermissionService and AppIdPermissionPolicy consult override hooks. PackageHooks.overridePermissionState returns NO_PERMISSION_OVERRIDE with no implementing override in the reviewed inputs. SpecialRuntimePermUtils has an empty special-permission list. No additional installer authorization was found there. This conclusion depends on the companion passes suppressing parser permission injection and role-based app visibility. A runtime switch alone does not cover those system-server paths.
* PackageInstallerSession keeps the GSF rejection and requires both current and original installer UIDs to be Shell for Core and Store. This restriction alone authenticates neither an APK nor a publisher. Normal package checks still apply. The system evaluates consent independently of the client. UPDATE_PACKAGES_WITHOUT_USER_ACTION is normal protection. An eligible update can still avoid a prompt when the installer explicitly requests that behavior and Android's ownership, source, version and other checks pass. The patch makes no promise to prompt on every update.

## Before an active build

**Messaging permissions.** Keep the companion out of the disabled product. Its manifest declares READ_GSERVICES and C2DM RECEIVE as normal permissions and com.google.android.c2dm.permission.SEND as internal|knownSigner. The companion also requests QUERY_ALL_PACKAGES. Frozen AppIdPermissionPolicy.kt checks hasAncestorOrSelfWithDigest against the known signer array. Any requesting app satisfying that signer lineage can qualify through this path regardless of package name. SEND can affect receivers protected by that permission even when the compatibility runtime is off. It does not supply installer authority.

Default to withholding this sender capability until the package, current user, UID membership and reviewed signing identity can be bound to Core alone. Check declaration ownership and duplicate declarations at install and update. Verify that a second requesting app with a shared test signer cannot obtain SEND, including after updates and revocation. Use isolated test identities. Validate delivery to a consenting fixture before enabling real messaging. Merely disabling the companion process cannot enforce this policy.

**Installer storage.** Frozen Lineage returns MOUNT_MODE_EXTERNAL_INSTALLER for INSTALL_PACKAGES or an allowed installer app-op on a package in the UID. This restores ordinary Lineage behavior, including potential Android/obb access after allowing unknown sources. Withhold unknown-source approval when unnecessary. For a future active build, evaluate a separate, default-off ALLOW_ACCESS_TO_OBB_DIRECTORY decision for the app-op path. Require an explicit Settings choice, verify package-to-UID binding, reject ambiguous shared UIDs, and test remount on grant and revoke. The disabled build provides no separate OBB switch. Test against a disposable app's synthetic expansion file.

**Regression checks.** On a disposable target compare unprivileged fixtures with and without an installer request against stock. Check unknown-source state and cancellation, unrelated app visibility, actual installer attribution, rejection of mismatched update signatures, and the standard eligible-update case. Repeat with runtime disabled after a reboot. Inspect the final product manifest and permission allowlists before any device deployment.
