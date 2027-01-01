# Signed catalog checkpoint

The [offline checkpoint](../../scripts/play-merge/catalog-checkpoint/checkpoint.py) remembers the highest accepted GrapheneOS catalog timestamp and exact digest across Linux process restarts. It stores a single signed metadata file in a dedicated private directory. **Success gives no install authorization.** No package, permission, version ceiling or update channel changes. The [release guard](play-update-policy.md) remains closed.

## Reproduce the tests

Use the reviewed December 21 catalog directory with `build.gradle.kts` and `metadata.1.0.sjson`, Python 3 with cryptography and a private temporary root on a local Linux filesystem.

```sh
TMPDIR="$PRIVATE_TMP" python3 -IB scripts/play-merge/catalog-checkpoint/test.py "$CATALOG" -v
```

Eight tests passed on three consecutive runs. The real snapshot exercises signature verification, a fresh process, inclusive age limits, missing or damaged history, invalid signatures and unsafe file handling. Since there is no newer signed fixture, three tests substitute synthetic authenticated records to exercise the real storage and comparison code. They cover conflicting equal times, rollback, failures before and after rename, and six concurrent writers. This simulates interruptions without testing actual power loss.

## Checkpoint contract

The command takes trusted, explicit Unix seconds for the review time and maximum permitted age. There is no default expiry policy. Use a dedicated state path outside the catalog and repository. The first call requires a previously nonexistent directory and an independently established new trust history.

```sh
python3 -IB scripts/play-merge/catalog-checkpoint/checkpoint.py "$CATALOG" "$STATE" \
  --now "$REVIEW_TIME" --max-age "$MAX_AGE_SECONDS" --bootstrap
```

Omit `--bootstrap` on every later call. Never automatically retry with it after failure. The [verifier](../../scripts/play-merge/play-index.py) authenticates the pinned upstream key source and signed metadata, enforces the reviewed initial floor and retains an independent host-clock future check. The checkpoint additionally requires the candidate timestamp to be between review time minus maximum age and review time, inclusive. An expired previous record still sets the minimum timestamp. Only the **signed timestamp** advances the floor. A repeated timestamp requires identical signed bytes by SHA-256.

Writers lock the same mode 0700 directory through verification and replacement. Every invocation reauthenticates the previous record unless explicitly creating new state. Replacement syncs a mode 0600 temporary file, renames on the same filesystem and syncs the directory. After interruption, retry ordinary verification against the surviving record. Missing or invalid history stops processing. A crash during bootstrap may require independent recovery.

Assume trusted, stable parent directories, a trusted clock and policy, cooperative local writers, and reliable locking and sync. This cannot detect privileged or same-UID replacement with an older authentic record, deletion of the whole history followed by manual reinitialization, or filesystem snapshot rollback. Recover from an independently trusted timestamp and digest or stop. No version or APK selection follows from a metadata timestamp.

## Upstream comparison

On January 1, 2027 at 11:56 UTC the [production endpoint](https://apps.grapheneos.org/metadata.1.0.sjson) returned the same signed December 21 snapshot, timestamp `1797878545`, SHA-256 `d0f09f5231386d36875411de4fce7b70cbaa33259d9ececc64e3737e94bd1b38`. The [upstream retriever](https://github.com/GrapheneOS/AppStore/blob/afd5ea746be3311dbb6fca940cb87ccf532dd279/app/src/main/java/app/grapheneos/apps/core/RepoRetriever.kt#L22-L126) verifies the signature and applies the higher of its minimum and current catalog timestamps. The explicit age window and equal-time digest rule here are local safeguards. The metadata's age alone does not imply GrapheneOS revoked or expired it.

[GrapheneOS distributes both packages via its App Store](https://grapheneos.org/usage#sandboxed-google-play-installation). The [current framework](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/services/core/java/com/android/server/pm/PackageInstallerSession.java#L5191-L5237) treats that delivery path separately from Play-origin updates. The [config 179 limits](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/1e9a6448477e0b2ec4462fe3f96138bb4d94a85c/gmscompat_config#L332-L339) are unchanged. Neither the signed metadata nor a successful checkpoint proves [Android 16 compatibility](play-config-path.md) or grants the port first-party installer status.
