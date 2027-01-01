# Detecting stale installer reviews at AppOps publication

Host experiment only. No service patches, permissions, install paths or package changes. The [AppOps replay](play-installer-appops.md) found that a listener can see a mode change late or miss direct removal. This experiment checks freshness using the objects Android publishes with the modes.

## Reproduce

Use the frozen Lineage 23.2 tree with JDK 21 and Kotlin, the existing offline Android 16 host cache and an independent private scratch directory.

```sh
mkdir -m 700 "$scratch"
python3 -IB scripts/play-merge/installer-revocation/test.py "$frozen" "$cache" "$scratch"
```

Seven Android 16 Robolectric tests passed. The runner checks SHA-256 pins, compiles the full frozen Kotlin AccessState and immutable collections alongside selected editor, removal, listener and publication methods, then runs the tests offline through the Android lab. It relocates the Kotlin package in temporary storage to avoid linking the framework jar's bundled implementation. The service shell uses two real policy extracts, synthetic users and an injectable persistence callback. It omits disk I/O, actual system_server initialization, Binder, external listeners and session commits.

## Why the identity pair works here

Under `frameworks/base/services/permission/java/com/android/server/permission/access/`, `AccessCheckingService.kt` lines 51 and 302–319 publish a volatile state after the write call and before listener dispatch. `AccessState.kt` lines 423–427 and 480–504 expose the user's UID and package mode maps and copy their references into the next editable user. `immutable/MutableReference.kt` creates a fresh mutable copy on the first edit of that reference. Either map can change independently. A key can even go from absent to denied and back to absent.

`InstallerGeneration.kt` keeps weak references to both **Owner-wide** maps, plus the original UID and package name. Capture and comparison each use one live service snapshot. Comparison uses object identity, never hash codes or equality of the final modes. Missing state, collected maps or changed binding fail closed. The token cannot show whether a grant exists. Capture succeeds even with no stored modes.

The replay established the following behavior.

- Repeated approval and repeated reset at default preserve freshness. Copying unrelated package-version data or editing another user also preserves it.
- Revoke then approve, pruning the last entry, direct removal, package and app-ID removal, user deletion and recreation invalidate old evidence. An edit restored in the same transaction also invalidates it. A no-op removal of an absent entry preserves freshness.
- A throw inside the edit or at the simulated write boundary leaves the published maps intact. An exception in the post-publication listener leaves old evidence stale.
- A separate thread read the old generation while the writer was paused before publication and the new generation while the listener still held the mutation lock.
- Independent temporary negative controls omitted one comparison at a time. Omitting UID identity failed three tests. Omitting package identity failed five.

## Integration limits

A future server-side adapter for `installer-source/OwnerInstallReview.java` could capture the generation before reading trusted policy, then check it after those reads and again whenever returning the same Policy object. On mismatch retire the review. Never replace the token on an existing review even if the current modes look identical. Keep it internal to the permission service process. Resolve the real calling identity separately and retain Android's source approval, per-install confirmation, restrictions and all normal checks.

Any Owner app's AppOps edit can force another review. This conservative scope may cause excessive retries. Measure it before considering adoption. The check depends on the frozen copy-on-write discipline. In-place changes to published data or republication of old maps would invalidate the design. Uninstall with no stored modes, replacement, UID reuse, user lifecycle, policy changes outside these maps, caches and session identity require independent checks. The interval from a successful comparison to use across services remains open. This experiment authorizes nothing and establishes no device behavior.
