# Core-only C2DM sender experiment

**Host experiment, excluded from the ROM.** This pass returns three changed files in memory. No active product build, existing source tree, Android permissions or Google APKs are modified. [The baseline audit](play-sender.md) still blocks activation.

## Reproduce

Use the pinned disabled companion and GmsCompat overlay as TREE, the frozen Lineage checkout as FROZEN, and the existing Soong directory ending in `out/soong/.intermediates/frameworks/base` as BASE. Run from the public repository.

```sh
python3 -I -B scripts/play-merge/send-policy/policy.py "$TREE" "$FROZEN"
python3 -I -B scripts/play-merge/send-policy/test.py "$TREE" "$FROZEN" --base-intermediates "$BASE"
```

Both commands take AppIdPermissionPolicy.kt and PermissionService.kt directly from FROZEN. They ignore any permission services in TREE. TREE supplies only the disabled GmsCompat.java and the companion manifest and signer array. The first command prints output digests only. The second uses the checkout's JDK 21 and Kotlin compiler. Omitting the optional BASE argument skips both the full permission module compilation and the real-framework helper typecheck. Test classes exist only in a temporary directory. Five SHA-256 pins cover both permission service sources, the disabled GmsCompat implementation, and the companion manifest and signer array. Review new versions before changing pins.

## Why change Android permission policy?

The reviewed Store receiver requires SEND from its sender. Store does not request SEND. Restricting the companion's signer list to the latest Core certificate would still authorize other requesting packages sharing that certificate or its descendants. A receiver in another app will not consult companion Binder authorization. A system permission decision must enforce any extra restriction.

Overlay3 leaves PackageExtInit.run empty. Its synthetic package ID cannot prove identity. The helper checks Android package state and current signing details from the permission snapshot. It also checks the observed PackageState in PermissionService, since lookups may span distinct snapshots. It never performs a PackageManager call or external IPC inside permission evaluation.

* **Companion manifest.** Remove its SEND, RECEIVE and READ_GSERVICES declarations together. Core 263234035 already declares all three. The unused signer array remains inert. Preserve Android's standard duplicate permission checks, the original APK and its permission definitions. Do not enable the donor parser suppression of those definitions.
* **AppIdPermissionPolicy.evaluatePermissionState.** Before the missing-package and shared UID grant retention paths, reject ineligible SEND and clear existing flags for that permission at reevaluation. For eligible Core, run the existing permission logic unchanged. This is a veto only.
* **PermissionService.** Check the actual UID against the resolved package and exclude missing-package system UID fallback for SEND. Guard isPermissionGranted before reading prior grants, covering standard UID checks, package checks and the granted-permissions listing. Successful eligibility still requires the original Android check.

The helper accepts only Owner user 0, an ordinary application app ID, a singleton package mapping, no shared user, and explicit installed, visible, non-instant user state. It rejects privileged and system apps. Both package names must equal com.google.android.gms. Core must request SEND, match version 263234035 and present exactly the reviewed current signer and ordered signing lineage. All three declarations must be reconciled, manifest-defined and owned by this package and app ID. RECEIVE and READ_GSERVICES must be normal. ParsedPermissionUtils applies PermissionInfo.fixProtectionLevel, so Core's legacy SEND level 3 must resolve to signature plus privileged. An unexpected owner or permission level denies SEND. This pass adds no extra limits on recipients of the two normal permissions.

## Host evidence and remaining risks

The transform changed only the expected three files. Repeat application and independent drift in each pinned input were rejected. The extracted Kotlin helper compiled against local framework, services.core and services.permission-pre-jarjar classes. The same helper passed 58 synthetic Kotlin cases with two eligible results and 56 denials, including changed signer histories, shared membership, missing users, stale observed identities and collisions. The fixture substitutes digest values and Android types. It exercises eligibility, not Android signature verification or real grants. The isolated module check compiled 71 Kotlin sources into 143 classes including both transformed services and TiroSender, with warnings in stock sources. Each compiler invocation used a 2 GiB heap ceiling. The module uses the frozen framework and services.core jars and validated jar paths from the module’s Soong classpath, excluding the compiled permission module. Only the separate helper typecheck uses the prebuilt permission module. This does not cover a product build, DEX processing, boot or runtime grants.

* **Installation order matters.** Removing the companion declarations loses its early definition of normal permissions. Core should own the names before Store or other requesting clients are installed. Existing clients may miss grants, particularly on this daily phone. Do not assume a working migration. Check actual declaration ownership and grants before any rollout. If another app owns the names, stop and investigate. The pass neither reserves names before Core installation nor resolves conflicts by force.
* **Fail-closed compatibility risks.** Core declares a shared UID with a max SDK resource resolving to 35 on v36. ParsingPackageUtils checks the shared UID migration flag. Verify the effective UID membership after clean install and upgrades. Sparse user state, retained shared membership, version changes or missing signing history deny SEND. Android's default user state can report installed even without an explicit entry.
* **Before considering activation**, validate the complete permission service in a disposable product build. Check permission cache invalidation, restored grants, user-state transitions, signer rotation, UID reuse, shared UID changes and definition replacement on a disposable target. The experiment has no OTA reconciliation sweep and does not change framework-wide system exemptions or external caches. Confirm unchanged ordinary permissions and test end-to-end notification delivery to a consenting fixture after restart and update. No such device test has run.
