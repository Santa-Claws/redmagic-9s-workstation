# Restricting expansion-file access for a future ordinary Store

**Disabled host experiment.** A source approval on frozen Android 16 can change storage access for the whole UID. An ordinary Store could keep the default mount even during an approved installation by excluding its verified UID from the app-op branch of StorageManagerService.getMountModeInternal. The [original observations](play-installer-storage.md) explain why the reviewed Store still cannot request installations and how the pinned donor separates OBB approval. The fixture neither enables that Store nor imports donor permissions.

## Decision

The replay keeps the existing INSTALL_PACKAGES grant branch intact. It changes only the expression deciding whether an already allowed source operation contributes installer mode.

```java
if (hasInstall || (hasInstallOp && !restrictObb(uid, packagesForUid))) {
    return StorageManager.MOUNT_MODE_EXTERNAL_INSTALLER;
}
```

The new exclusion defaults off. It needs the Owner's full ordinary UID, exactly one matching member, and a current verified observation of a non-shared ordinary Store matching the reviewed package, signer, version, complete file inventory and package generation. The UID membership is authoritative for this decision even if the package argument is absent or inconsistent. The experiment consumes synthetic observations. An optional historical catalog check independently authenticates the reference files. Neither proves any installed package identity.

Unrelated apps, other Android users, shared UIDs, privileged installers, disabled or stale observations and changed packages retain stock behavior. **Stock fallback can include broad OBB access.** An active product must withhold this experimental source route unless it can establish the current binding before approval and keep it valid throughout the session. Never promise isolation on stale evidence. See the [committed identity review](play-installer-committed.md). No settings, manifest, AppOp, session, signature verification or permission grants change here.

## Effective paths under test

* Frozen StorageManagerService lines 4512–4520 and 4868–4872 connect the permission-checked media query and internal launch query to the same mount decision. The experiment runs that decision with synthetic service dependencies.
* Frozen ProcessList lines 1809–1867, 1924–1947 and 2440–2451 supply the group and isolation logic. With a simulated allowed operation, the verified target receives default mode. The installer branch contributes no EXT_OBB_RW_GID and the target remains eligible for storage directory isolation with vold isolation enabled. The harness assumes ordinary initial groups and no independent all-files permission.
* The frozen MediaProvider methods retain access to the caller's own expansion files. The special-case check for another package's Android/obb entry fails. Another package's Android/data entry remains denied. The original donor comparison is rerun without modifying the donor.
* Static inspection of core/jni/com_android_internal_os_Zygote.cpp lines 871–879 and 1954–1959 shows why the launch mode matters. Installer mode selects the installer mount and default mode selects the user mount. Actual storage directory binds also depend on a package data map and FUSE readiness at ProcessList lines 2526–2531. No native mount or real file operation runs here.

## Reproduce

From the repository root, supply a pinned frozen checkout and donor review tree as in the original storage check.

```sh
python3 -IB scripts/play-merge/installer-obb/test.py "$FROZEN" "$REVIEW" \
    --catalog "$CATALOG" --tools "$TOOLS"
```

Both this run and the synthetic run without the two options passed 144 baseline and 171 additional host assertions. The fixture extracts pinned source into a temporary Java file. It has no product output.

**Device status remains Not tested.** A live selector would require coherent package publication, invalidation across package or UID changes, and process lifecycle handling. A changed decision alone cannot withdraw existing mounts, groups or open files. Require a clean process start before relying on the option. Check cold start, replacement, denial, revocation, process restart and FUSE availability on a disposable target with a second app's synthetic OBB. Independent GIDs, other storage grants, previously shared descriptors, alternate volumes, platform policies and native enforcement remain outside this replay.
