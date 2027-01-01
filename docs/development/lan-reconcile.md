# Retrying a failed local network update

**Host experiment only. Keep per-app LAN controls unavailable.** One retry repaired transient app and SDK sandbox failures in this replay. It could not guarantee isolation during UID reuse or a permission change.

## Reproduce

Use JDK 21, 25 or 27 and the same trusted frozen LineageOS 23.2 sources as the [membership replay](lan-membership.md). Set `FROZEN` to the source root and run from the repository root.

```sh
(
    set -eu
    scratch=$(mktemp -d)
    trap 'rmdir "$scratch"' EXIT
    python3 -IB scripts/privacy/lan-reconcile/test.py "$FROZEN" "$scratch"
)
```

All three JDKs passed the 94 stock and 150 prior candidate assertions followed by **43 cases and 420 assertions** for this trial. Several cases require a failure to be reproduced.

The [runner](../../scripts/privacy/lan-reconcile/test.py) reuses the 21 source pins, candidate digest, extracted PermissionMonitor preflight, UID vacancy checks, compatibility logic and single-writer map methods. It changes temporary Java copies of the BpfNetMaps methods to return explicit write outcomes and distinguish a read error from an absent key. Package data, permissions, callback delivery and kernel operations are simulated. Nothing is installed or sent over the network.

## What the trial shows

* The [trial](../../scripts/privacy/lan-reconcile/Retry.java.in) checks both writes and both cached values. An error still counts when the old value matches. The active path recomputes Nearby permission and keeps the sandbox blocked. Failed UID retirement retains pair tracking.
* Each failed pair can request **one** delayed retry. The model limits outstanding extra posts to 16. Both the one-second delay and the cap are experimental. Canceled tickets still occupy a slot until dispatched. Stale callbacks cannot overwrite newer work. A rejected post, exhausted retry or uncertain owner leaves the operation unresolved.
* At 999 of 1,000 keys, the app fit and the sandbox failed. At capacity both failed. Freeing enough space before retry repaired the pair. A full map stayed incomplete. No unrelated key was evicted.
* In the [race controls](../../scripts/privacy/lan-reconcile/Cases.java.in), reassignment before retry stopped the stale operation. Reassignment **during** deletion let both key checks pass while the new owner lacked both blocks. A final ownership check caught visible reuse. A fresh permission check also caught a grant revoked during deletion. Both checks vetoed success, yet neither restored the missing block. A subsequent callback repaired it.

## Remaining limits

This trial covers active unshared application pairs and deferred UID retirement. Initial multi-package callbacks retain the prior path. Inactive cleanup and user teardown writes remain outside the retry. An unobserved reinstall under the same name and UID can look unchanged. A cache read cannot establish live packet behavior.

Before exposing controls, test authoritative package lifecycle ordering, a recovery callback for unresolved pairs and map capacity handling in platform tests. Verify [DNS](local-network-fix.md) and [packet coverage](local-network.md) independently.
