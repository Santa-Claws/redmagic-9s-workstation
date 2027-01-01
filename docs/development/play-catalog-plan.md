# Owner split import rehearsal

**Blocked for first install and updates.** The historical Core and Store both exceed the [reviewed version limits](play-update-policy.md). The pinned framework preview also denies an ordinary installer. A successful host run means those denials still reproduce. There is no installer, phone connection, permission grant or authorization token here.

Our review applies the limits at both entry points. The [upstream comparison](play-process-generation.md) separates that decision from Android 16's origin-specific update policy and the process transition in Play services 26.33.31.

[plan.py](../../scripts/play-merge/catalog-plan/plan.py) joins a locked, pre-existing [signed checkpoint](play-catalog-checkpoint.md), the [cache audit](play-catalog-trial.md) and the [signed split and ABI checks](play-sdk-split-plan.md). One reviewed catalog timestamp and digest must match the entire selection, including the separate v179 holder. The holder is an external prerequisite. It never becomes an install child.

The empty parent has two full children for Owner. Each requires user action. Each starts with its base and lists the remaining splits in filename order. There is no inheritance of old files.

| Historical child | APKs | Bytes read |
| --- | ---: | ---: |
| Core 263234035 | 12 | 229256453 |
| Store 85312740 | 7 | 71830857 |

After verification, the rehearsal reopens each expected regular file without following final symlinks and streams the exact signed length through SHA-256 in at most 256 KiB chunks. It discards the bytes and checks EOF, identity, change time, layout and snapshot consistency. It prints only a reproducibility digest for the plan. A later consumer cannot trust a reopened path based on this measurement.

## Offline test

Use a private temporary directory, Python with cryptography, frozen JDK 21, the reviewed host tools, the joint7 preview tree and the two private caches. HOLDER is the directory containing the v179 base. No package is downloaded or executed.

```sh
PATH="$FROZEN/prebuilts/jdk/jdk21/linux-x86/bin:$PATH" TMPDIR="$PRIVATE_TMP" \
  python3 -IB scripts/play-merge/catalog-plan/test.py \
  "$CATALOG" "$HOLDER" "$FROZEN" "$PREVIEW_TREE" "$HOST_BIN"
```

The test bootstraps a disposable checkpoint at the historical catalog timestamp with a one-second window. It does not establish present freshness. For a read-only check against existing checkpoint state, replace test.py with plan.py and append `"$STATE" --now "$TRUSTED_UNIX_SECONDS" --max-age "$MAX_AGE_SECONDS"`. A stale or changed snapshot must fail.

Measured digest `3b44b274334289c60a1d67e89e5d5fb762192d4f78ef5d95f318d56c3f2ba3c8`. All 16 negative cases passed across freshness, checkpoint mismatch, each role's signer, version and file selection, truncation, append, same-length corruption and symlink replacement.

## Confirmation boundary

The Java fixture runs frozen Android 16 methods from `frameworks/base/services/core/java/com/android/server/pm/PackageInstallerSession.java`. See user-action computation near 1117 and 2884, pending delivery near 2971, child traversal near 4374 and permission results near 5463. The fixture substitutes ordinary requesting-installer state, existing-package UIDs, receiver and handler callbacks. Twelve cases passed across both child orders, fresh and installed targets, accepting both or rejecting either child. Accepting one leaves the other pending. Rejection reaches the parent abort path. Accepting both only clears this pending-action branch. These cases establish neither the number of visible Android dialogs nor a successful install.

A future implementation would need a compatible fresh pair, a reviewed installer identity, checks of actual Owner package and signing state before updates, and hashing the same bytes written to sealed sessions. Test actual Android parent attachment, cancellation, restart and final package state on an isolated system before considering rollout. No session API runs in this rehearsal.

## Which source could deliver the pair?

A separate offline test runs the exact post-target-SDK validation blocks of four pinned `PackageInstallerSession.java` files. Supply the two upstream files below as `8209f.java` and `aac75.java` in UPSTREAM. This comparison reads no catalog or APK files.

```sh
PATH="$FROZEN/prebuilts/jdk/jdk21/linux-x86/bin:$PATH" TMPDIR="$PRIVATE_TMP" \
  python3 -IB scripts/play-merge/catalog-plan/origins.py "$FROZEN" "$PREVIEW_TREE" "$UPSTREAM"
```

752 branch checks passed. The test uses synthetic package lookups, an assigned Store identity ID, a configured first-party name and release settings with optional overrides off. It tests initial installs, version changes and equal versions. The table describes **only this extra guard** for Core and Store. All ordinary Android checks remain separate.

| Source | Ordinary third-party request | Recognized Store request |
| --- | --- | --- |
| Frozen Lineage 23.2 | No extra guard here | No extra guard here |
| [GrapheneOS 16 QPR2](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/services/core/java/com/android/server/pm/PackageInstallerSession.java#L4927-L4988) | Blocked | Within session limit or equal to existing version |
| [GrapheneOS 17 QPR2](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/services/core/java/com/android/server/pm/PackageInstallerSession.java#L5182-L5249) | Blocked | Equal to existing version only |
| Disabled joint7 preview | Blocked | Blocked |

Both upstream branches treat a Store name without the expected package ID as an ordinary requester. Both skip this extra origin check for the configured first-party source, a missing initiating package or a current Shell installer. The preview requires both current and original Shell UIDs at this check. No ordinary source inherits that exception. Both upstream versions and the preview independently reject GSF here.

The test also executes the pinned preview client’s `PlayStoreHooks.java` limit assignment (lines 92–99) and `PackageInstaller.SessionParams` field initializer. The latter starts at `Long.MAX_VALUE`. The former supplies the per-target configuration value. This field travels in a parcel. A supplied session limit alone cannot establish trusted release policy. The preview’s origin guard does not evaluate this field. Our independent [version gate](play-update-policy.md) still rejects the historical pair. No live call path, parcel processing, package identity derivation or install permission was exercised.

**Downstream requirement.** Keep ordinary delivery closed until a trusted system-side check binds the current and original untransferred installer UID to the Owner, dedicated package and pinned signing identity, and verifies the exact fresh pair independently of caller-supplied parameters. Reject missing attribution and cross-user effects. Recheck installed state at commit and retain explicit Android confirmation. The 17 branch comments describe adding splits, but this particular guard checks version equality alone. Keep same-version replacements closed unless a separate review can establish an unchanged base and installed splits, authorized new split names and digests, and no removals. No such exception was added.
