# One signed startup flag per review

**Host only.** The joined 1011 `GmsHooks.java` lines 123–125 initialize `GmsFlagOverrides` only in the Core main process. The lookup rejects Store, secondary processes and mismatched contexts before binding. The two supported Phenotype rules are unconditional booleans set to false in the signed v179 fixture.

| Rule | Namespace | Field |
| --- | --- | --- |
| EXTERNAL_IDS | com.google.android.metrics | add_external_experiment_ids |
| BACKUP_LOG | com.google.android.gms.backup | PhotosReliability__log_bbg1_backup_state_from_scheduled_task |

The names identify the fields. These checks establish no behavior inside Google software.

## Lookup contract

Construct one `FlagLookup` per question with the main process, trusted local peer and configuration generation checks, a rule and a listener. Call `begin()` on the main thread. The SDK implementation combines [the local Owner snapshot](play-services-owner.md) with the supplied generation three times around the exchange. The [typed review](play-services-config-full.md) checks both wire replies against a fresh independent signed holder read. The [typed trial](play-services-typed-trial.md) supplies the additional digest of unprojected fields. Only the staged typed session defines `beginTyped()`, so the original projection-only session cannot accidentally satisfy the API.

On success the listener may call `preview.take()` once on the main thread during the callback. Returning, closing, consuming or reaching the five-second deadline invalidates that preview. Failure returns no preview. There is no generic key argument or retained flag map. The returned primitive describes one observation. A caller could copy that primitive, and a package could change after the last check. Never cache a decision or use it for authorization.

## Why guarded flags stay out

The local parser leaves the process-specific permission cache null. The joined `GmsCompatConfig.CREATOR` lines 129–136 populate it during enabled parcel reads. On the raw model the host reproduced a null dereference in `GmsCompatConfig.shouldSpoofSelfPermissionCheck` line 68 through `GmsFlag.shouldOverride` and `GmsCompat.hasPermission`. Guessing a permission result could select an override.

A **separate host comparison** copies only flags with `permissions == null` into an empty model before the consumer sees it. The real joined dispatcher emitted all 30 unconditional Phenotype entries and omitted all three guarded keys. No permission calls occurred. Applying that output as a map leaves either original Boolean intact for each omitted key. This verifies absence of writes in the output model only. It cannot restore previously applied overrides or predict receiver persistence. No cache was populated, no guarded condition changed and no Gservices entries were included. The SDK lookup remains restricted to the two rows above.

## Offline replay

Use the same inputs as the [full comparison](play-services-config-full.md), including the actual signed v179 base APK as data outside the classpath and a private empty workspace.

```sh
umask 077
python3 -IB scripts/play-merge/services-startup-flags/test.py \
    "$FROZEN" "$SDK_SYSTEM" "$JOINED" "$SESSION_SRC" "$COMPANION_1011" \
    "$DELIVERY" "$CACHE" "$OFFLINE_DEPS" "$PRIVATE_SCRATCH"
```

Fourteen Java files compiled with public SDK 36 and the data-only model. Five Android 16 host tests passed. The host uses joined framework classes, synthetic Owner and peer generations, a simulated Binder and PackageManager records, and the actual signed APK verifier on its file-read path. Eight independent lookups matched the output of `GmsFlagOverrides.applyOverrides()` across four simulated permission combinations. The [consumer fixture](play-services-config-client.md) intercepts intents in memory and removes two diagnostic log statements. Fourteen failure cases cover generation changes, stale replies, cleanup failures, cancellation, timeout, package replacement and missing holder. Additional controls reject stale, repeated and out-of-scope reads.

No application was installed, no live settings were read, and no real broadcasts, permissions, policy changes or startup hooks were enabled. This exercise supplies neither a live peer trust policy nor release clearance for the historical versions.
