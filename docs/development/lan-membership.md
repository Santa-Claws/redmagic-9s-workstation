# Local network controls and UID membership

**Host experiment only. Keep the LAN switch unavailable.** The [Owner routing controls](app-routing.md) cannot promise isolation from local devices, Tailscale peers or the Linux guest. This replay changes no Android policy. It does not install the [UID cleanup candidate](local-uid.md) or enable local network protection for Instagram.

## Replay

Use the trusted, frozen LineageOS 23.2 source checkout and JDK 21, 25 or 27. Run from the repository root with `FROZEN` set to that checkout. Keep scratch space private and outside the checkout.

```sh
(
    set -eu
    scratch=$(mktemp -d)
    trap 'rmdir "$scratch"' EXIT
    python3 -IB scripts/privacy/lan-membership/test.py "$FROZEN" "$scratch"
)
```

The [runner](../../scripts/privacy/lan-membership/test.py) checks 21 Android source hashes and the generated PermissionMonitor digest. It reuses the UID replay and extracts methods from CompatChange, PlatformCompat, PermissionMonitor, BpfNetMaps and SingleWriterBpfMap. Package membership, callbacks, Nearby permission results, kernel operations and injected errors are simulated. No packets or Android services are involved.

The stock replay passed **94 assertions** and the candidate passed **150**. Some assertions deliberately reproduce failures.

* For a **shared UID** with one eligible and one ineligible package, both versions preserved the prior map state. Identical membership could leave both keys present or both absent. A UID policy cannot isolate one shared owner.
* After a **Nearby Wi-Fi devices** grant, a failed delete retained a block. After revocation, a failed insert left the app key missing. The SDK sandbox stayed blocked. Clearing the fault did nothing until another explicit permission refresh. A permission change between the check and the write can also leave stale state.
* The frozen `netd.c` declares a **1,000-key hash map**. An app and its SDK sandbox can consume two keys. With one spare key the app fit and the sandbox did not. Freeing space did not repair the missing entry.
* During **UID or user removal** in the candidate, a failed delete left an untracked key. A duplicate removal did not repair it. A simulated late callback could also recreate a removed user's pair.

## Next step

Test the platform PermissionMonitor with explicit write outcomes. Keep a failed pair pending, revalidate ownership and user lifetime before a bounded retry, and verify both keys before displaying success. Treat shared or uncertain ownership as unsupported. Validate actual callbacks, the separate [DNS cleanup](local-network-fix.md) and [packet coverage](local-network.md) before exposing controls.
