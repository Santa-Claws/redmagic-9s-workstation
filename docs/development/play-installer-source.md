# Verify Store identity before reviewing an install request

**The verified Store 85354840 remains ineligible.** Android 16 parsed the complete signed seven-file package. Its effective requests include privileged `INSTALL_PACKAGES` and omit ordinary `REQUEST_INSTALL_PACKAGES`. Both source-trust inputs gave the same missing declaration. The original request set remained unchanged.

## Reproduce offline

Start with the [1011 package and Android 16 host inputs](play-services-identity.md). Use an empty private scratch directory outside all input trees.

```sh
python3 -IB scripts/play-merge/installer-source/test.py \
  "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" "$CATALOG" "$HOST_DEPS" "$SCRATCH"
```

The trial verifies 19 signed APKs and the checkpoint, runs the existing 53-class control, then compiles the [observer](../../scripts/play-merge/installer-source/OwnerInstallReview.java) against the ROM's services classpath. The Android 16 offline suite passed 16 tests. The 1009 package-snapshot suite independently passed its original 15 after sharing the map checks. Neither suite executes Google APK code.

## What the observer checks

* A fresh review requires an explicit Owner policy, unlocked exclusive membership, a single ordinary caller, explicit opt-in and available source policy. The synthetic policy tracks source trust separately from the manifest.
* All package maps and filtered lookups must agree on UID, version, signing lineage, code locations, split order and a visible installed package with one explicit user state. The comparison rejects hidden, shared, instant, system, privileged and disabled-system aliases. It never asks the unfiltered list to establish caller visibility.
* The fixture measures the read-only APK mount outside package-manager calls. It checks the ordered digest of the base and six splits against the authenticated historical set. Interchanging two same-length feature APKs fails. A device would need stable file identity across the read and a trusted installer receipt. Do not hash files inside package locks.
* The record holds a weak reference to the package publication. Equal version numbers from different objects fail. A replaced policy object with equal values also fails. Revocation followed by identical reapproval makes the old record stale. The test deliberately changes publication after hashing and during observation.
* A regression test replaced policy inside the final package read. The initial implementation missed this change. Checking policy again after the read made the regression pass. These are consistency checks at observation time. They cannot reserve a future install or make concurrent services atomic.

## Remaining work

The test uses real parsed packages, Android signing types and PackageSetting with a synthetic `Computer` proxy. No app, Binder caller, running package manager, AppOps service or installer receives this record. The actual `PackageManagerService.snapshotComputer()` can return live state while holding the package lock. A trusted producer needs a committed snapshot and [revocation tracking](play-installer-appops.md) tied to state publication. Only that producer could supply the policy facts assumed here.

The observer has no allow decision. A future source design must reconcile Android's source list, caller query and both installer front ends, keep [confirmation](play-installer-consent.md) separate, preserve unarchive and library boundaries, and repeat the veto at dispatch. [The ordinary publisher path](play-installer-options.md) remains preferable if a compatible signed release appears.
