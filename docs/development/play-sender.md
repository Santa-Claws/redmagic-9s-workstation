# C2DM sender contract

**Active integration remains blocked.** Keep the companion and Google packages out of the disabled product. Manifest permissions can be reconciled by Android even if application hooks never run. This audit changes no manifests, package manager code or installed state.

## Reproduce offline

From the repository root, point COMPANION at the transformed 1009 module directory, CATALOG at the private authenticated snapshot and TOOLS at the trusted host binaries. Use Python 3.11+ with cryptography. Use a stable local copy with no concurrent writers.

```sh
python3 -I -B scripts/play-merge/sender.py "$COMPANION" --catalog "$CATALOG" --tools "$TOOLS"
```

Omit both options for the source and model checks only. Success means the expected **broad** baseline was reproduced. Add `--require-active` for a release check that exits nonzero even on this exact baseline. It is a deliberate refusal until an active implementation has been reviewed. It has no effect on build scripts unless called.

The script pins the companion manifest and signer array, checks the exact requested and declared permission sets, and models an additional denial policy. Full mode reuses `play-apks.py` to check the signed historical catalog, version, split set, hashes, signatures, source stamps and signer histories. It then checks relevant declarations, requests and receiver boundaries from aapt2 across all 19 reviewed APKs. It does not resolve overlay values, inspect the final merged companion APK, evaluate runtime code or prove current update availability.

## Observed permission contract

| Input | Findings |
| --- | --- |
| Transformed companion 1009 | Requests FOREGROUND_SERVICE, FOREGROUND_SERVICE_SPECIAL_USE, POST_NOTIFICATIONS, QUERY_ALL_PACKAGES and its own signature permission. Declares SHOW_UI as signature or privileged and SIGNATURE_PROTECTED_PERMISSION as signature. |
| Companion messaging declarations | READ_GSERVICES and C2DM RECEIVE are normal permissions. C2DM SEND is internal with knownSigner using two entries from res/values/arrays.xml. |
| Core 263234035, 12 APKs | Requests all three. Also defines the same three permissions. Its SEND protection value 3 is legacy signatureOrSystem, normalized to signature plus privileged in PermissionInfo.fixProtectionLevel. Its GcmBroadcastReceiver is unexported and protected by SEND. |
| Store 85312740, 7 APKs | Requests RECEIVE and READ_GSERVICES. Its exported FirebaseInstanceIdReceiver requires SEND from a caller. Store does **not** request SEND in these inputs. |

The companion list includes the current Store signer, also an ancestor of Core, and the current Core signer. In frozen Lineage `AppIdPermissionPolicy.kt` around lines 1058 and 1715, internal permissions can qualify by protection flags for a requesting package. `SigningDetails.hasAncestorOrSelfWithDigest` accepts any matching ancestor or current certificate for a single-signer lineage. Multiple simultaneous signers use a different all-signers test. Both studied histories qualify for this signer branch. Qualification alone demonstrates no actual grant to Store. SEND governs access to protected receivers, separate from permission to display notifications.

## Proposed active policy

1. Preserve Android's normal permission ownership and signature checks. Decide which package will legitimately own each of the three declarations before enabling the companion. Core and companion both define them. Donor GmsCoreHooks.ParsingHooks suppresses Core declarations. Do not assume that behavior in the trimmed build or enable package-name-only permission rewriting. Check clean installation in both orders, update reconciliation and duplicate-owner failures. Moving normal permissions can change grants to already installed clients.
2. Narrow the companion known-signer list to the reviewed current Core certificate as a first filter if the companion owns SEND. This excludes this Store history, but still accepts other packages using the Core key and descendants. It cannot establish package identity. Keeping Core as declarer alone also fails to provide unique package binding for a signature permission.
3. Require an additional **denial-only** condition for SEND. Preserve all normal Android decisions and deny unless the owner, installed user, explicit request, unique UID membership, exact Core package and reviewed current signer and history are independently validated. Reject unknown signers and rotations pending review. Reconcile stored grants on OTA, package replacement, shared UID membership changes, user removal and missing-package states. Android can preserve old grants for incomplete shared UIDs. A check only at initial installation or inside the companion RPC provider misses other paths.
4. Keep the receiver's SEND requirement. Never grant SEND to Store merely to allow receipt. Verify a controlled client can register and receive a genuine test notification from Core with consent, including after reboot and update. Confirm that denying notification display still works. Separately confirm an unrelated fixture with a shared test signer cannot obtain the corresponding test permission, including under UID changes. Use isolated fixture identities and an independent test permission. Check actual grants per UID and the final product manifests before live use.

Host checks passed on the pinned source and full APK subset. The synthetic predicate accepts the intended Core case and rejects eleven negative cases including shared signer, wrong package, unreviewed rotation, missing platform grant and ambiguous UID. Separate negative runs rejected source drift in both files, incomplete CLI arguments and active mode. No package was installed, no messages were sent and no Android grant was exercised.
