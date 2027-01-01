# Android 16 bound endpoint retirement trial

**Passed twice on the RedMagic 9S Pro, LineageOS 23.2, API 36, Owner, SELinux enforcing.** On 2027-01-01 the disposable signed pair passed the complete sequence below twice in one installation. Each run started and ended at Home. We confirmed both APK hashes before launch, separate app UIDs, both event sequences, then removal of both packages and the trial permission. No Google binaries or accounts were involved.

A client reconnecting to the same intent can receive its previous, unusable proxy while a different binding keeps the service alive. Simply requesting another binding can therefore repeat the failure. Keep retries bounded. Let the service finish teardown before expecting a fresh connection. The diagnostic action variants are not a production retry strategy.

**Build evidence.** Two independent unsigned builds produced byte-identical APKs. API 36 Java compilation, D8, TraceReferences, ZIP and DEX checks, both binary manifest pins and ten manifest mutation controls passed. The builder defaults to dummy signer digests for offline compilation. Those outputs are unsuitable for installation.

## What the trial isolates

The [builder](../../scripts/play-merge/services-retire-trial/build.py) runs the pinned [retirement transform](../../scripts/play-merge/services-lifecycle/receiver.py) on the SDK service. It verifies that the entire resulting nested Receiver stays byte-identical. The private [1011 subset](play-services-read-trial.md) keeps the two ordinals and uses a fixed synthetic word. Peer authentication uses the disposable package names, distinct ordinary Owner UIDs and the exact trial signing histories. The synthetic receiver accepts just this one caller. Neither APK requests network, account, storage or platform permissions. Only the client requests the pair's signature or known-signer permission. Both exported activities require DUMP from the launcher.

[Run.java](../../scripts/play-merge/services-retire-trial/Run.java) uses three explicit actions on Start. An inert HOLD binding preserves the service instance when A loses its last connection. A separate [Status](../../scripts/play-merge/services-retire-trial/Status.java) binding in the same remote process survives Start's destruction. Status returns two callback counters to the verified caller. The worker checks those counters relative to a baseline and retains the actual client proxies. No started service, alarm or persistent state is involved.

The frozen Lineage 23.2 files explain the expected behavior. In frameworks/base/services/core/java/com/android/server/am/ActiveServices.java lines 6888–6922, the final disconnect is tracked by intent binding. Lines 4449–4479 can deliver the existing Binder on reconnect. In frameworks/base/core/java/android/app/ActivityThread.java lines 5610–5619, returning false from onUnbind skips the request for a rebind callback. These observations are specific to this Android build. Each denial requires **both** connect and getConfig to throw SecurityException on a live remote handle. Binder death, a missing proxy, an unexpected fresh binding, a rejected live control or a timeout fails the run.

## Reproduction

Use the frozen source root, its Android 16 stock out directory, and the 1011 directory under services-input. PRIVATE must be an existing mode 0700 work directory outside those sources and the checkout.

```sh
python3 -IBu scripts/play-merge/services-retire-trial/build.py \
    "$FROZEN" "$STOCK_OUT" "$BUNDLE/1011" "$PRIVATE/unsigned"
```

A separately authorized Android trial can use a fresh output name and append `--sign-trial`. This invokes the original disposable signing helper once and verifies the client lineage and receiver certificate. The temporary build directory contains the disposable keys and is removed on exit. The builder emits receiver.apk, client.apk and SHA256SUMS. It performs no device operations.

On one unlocked Owner-only API 36 test device, ensure both package names and `org.redmagicworkstation.retiretrial.receiver.READ_TRIAL` are unused. Install the matching signed receiver first, then the client. Confirm both installed APK hashes, distinct UIDs and the custom permission. Launch `org.redmagicworkstation.retiretrial.receiver/.Prime` explicitly. From Home launch `org.redmagicworkstation.retiretrial.client/.Run` with action `RETIRE`. Leave it foreground until it finishes. Capture only the respective UIDs and test tags from this run.

| RETIRE_RUN sequence | Expected observation |
| --- | --- |
| LIVE_RETIRED | A succeeds before unbinding. After the callback both methods reject the retained handle. |
| CACHED_DENIED | The identical A intent returns the very same proxy, still retired. |
| NEW_LIVE_OLD_DENIED | B returns a different usable proxy while A remains denied. |
| DESTROYED_DENIED | B and HOLD are released. Both retired proxies remain alive and denied after Start's destruction. |
| RECREATED_OK | A now yields a third live proxy. Earlier handles remain denied. The new proxy rejects calls after teardown. |
| PASS | The independent status connection was released. |

The receiver's RETIRE_PEER sequence should be `PRIMED RETIRED RETIRED DESTROYED RETIRED DESTROYED`. HOLD carries no receiver and does not increment the retirement count. There is a 20-second activity watchdog. A stalled Binder call itself cannot be cancelled by that watchdog. Stop on any mismatch. Remove only the matching trial APKs and verify both packages and the permission are absent.

Normal Android teardown exercises onUnbind before onDestroy. This sequence cannot independently prove retirement by onDestroy alone. The [host lifecycle controls](play-services-lifecycle.md) cover isolated callbacks. The extra actions are laboratory controls only. Production clients must discard rejected handles. The trial provides no Play activation, service restart, login or policy delivery mechanism.
