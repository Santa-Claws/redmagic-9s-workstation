# Installed configuration replacement in one reader process

This disposable trial checks whether an ordinary Android 16 app detects a replaced configuration holder before returning a verified snapshot. It adds a controlled pause after verification and parsing, immediately before the [existing final PackageManager recheck](../../scripts/play-merge/sdk-delivery/Installed.java.in). The production selector and original [fresh-process trial](play-sdk-delivery-trial.md) remain unchanged. No compatibility rules run.

## Host build

Use the same five build inputs as the earlier trial. Reuse its original private signed holder batch. Supply the SHA-256 of its SHA256SUMS file from the trusted build record. Deriving the expected value from untrusted files would only check internal consistency. The separate output directory must be new, under private scratch of mode 0700.

```sh
python3 -IB scripts/play-merge/sdk-delivery-live/build.py \
  "$frozen" "$stock_out" "$joint7" "$catalog" "$config_cache" \
  "$batch" "$batch_sums_sha256" "$scratch/live"
(cd "$scratch/live" && sha256sum -c SHA256SUMS)
(cd "$batch" && sha256sum -c SHA256SUMS)
```

The builder verifies the earlier signed archives, including the same-size, same-signer, same-version changed control. Its only APK output is a new permission-free reader under a distinct synthetic name with an ephemeral signing key. It has one exact package query and one explicit singleTop activity. Any app could start this disposable activity or interfere with its sequence. Use a controlled target and remove it promptly.

The activity accepts only fixed action names. It never sends broadcasts, starts services, accesses the network or stores test state on disk. A background worker runs the original reader, including its temporary private APK verification file. Host checks verify that file is gone before either pause. No configuration, path, package identity or signer information is returned. Each process generates an unrelated random UUID for restart detection. No policy bytes are retained between reads.

## Optional API 36 user 0 measurement

Use one explicitly selected approved target and ensure both test names are unused across users. Abort on collision or ambiguity. Use only the three verified APKs below. Keep the phone unlocked, the reader in front, and the process alive for the entire run. Never force-stop, clear, update or restart the reader between steps.

```sh
r=org.redmagicworkstation.deliverylive.reader
h=org.redmagicworkstation.deliverytrial.holder
component="$r/org.redmagicworkstation.holderparser.Run"
adb install --user 0 "$batch/holder.apk"
adb install --user 0 "$scratch/live/live.apk"
```

For each row below, perform any specified holder replacement **before** sending its action. Replace only the synthetic holder using `adb install --user 0 -r "$batch/changed.apk"` or the corresponding `holder.apk`. Require Android installation success. Send the action once, replacing BEGIN with the row's action. Read only the aggregate from the targeted activity dump.

```sh
action=BEGIN
adb shell am start -W --user 0 --activity-single-top -n "$component" -a "$r.$action"
adb shell dumpsys activity "$component" | grep -Eo 'DELIVERY_LIVE [0-9a-f-]{36} [A-Z_]+$'
```

| Action | Replace holder first | Expected state |
|---|---|---|
| BEGIN | — | AUTHORIZED |
| CHANGED | changed.apk | REJECTED |
| RESTORE | holder.apk | RESTORED |
| CONTROL | — | HOLD_CONTROL |
| RELEASE | — | CONTROL_PASS |
| RACE | — | HOLD_RACE |
| RELEASE | changed.apk | RACE_DENIED |
| CHECK | — | CONFIRMED |
| RECOVER | holder.apk | PASS |

Wait up to 15 seconds for each expected result, rereading the dump while RUNNING. Require exactly one result and the same UUID throughout. Once a hold appears, complete the next step within 60 seconds including the installation. The wait is on a worker thread. Android may delay timers during sleep. A new UUID, a missing activity, an order failure, a timeout or any unexpected state invalidates the run. Stop and remove only the test packages installed here. Never interpret a process death as successful invalidation.

```sh
adb uninstall --user 0 "$r"
adb uninstall --user 0 "$h"
```

Verify absence with exact-name `adb shell pm path --user 0` checks. Skip cleanup of anything not installed by this run.

## Evidence and limitations

The SDK 36 Java and D8 reference checks, manifest and V2 checks, original and synthetic 83-case rejection suites and JVM lifecycle sequence passed. The JVM exercises the actual signed fixtures with modeled PackageManager metadata. It also tests restart or wrong order, early disappearance, no replacement, timeout and an intentionally stale metadata view.

In the host model, changing the update time during the pause caused rejection. Replacing the bytes while keeping all observed metadata unchanged produced **STALE_ACCEPT**. This means the reader returned the earlier authenticated bytes, never the unverified replacement. The negative control explicitly requires this observation for the current selector. It demonstrates why a second metadata lookup cannot guarantee freshness.

REJECTED and CONFIRMED require successful initial selection followed by a failed read. RACE_DENIED requires reaching the authenticated pause and resuming before rejection. Neither identifies an exact Android error. Even a successful device sequence cannot cover changes after the final check, package cache timing on other builds or arbitrary concurrent installation. The separate reader performs no policy activation. A future policy consumer would need an explicit lifetime and invalidation design.

### RedMagic 9S Pro result

All nine steps matched on the Android 16 tiro build. An unchanged pause and release completed normally. After replacement during the second pause, the reader rejected the snapshot, rejected the next standalone read and accepted the restored holder. The activity returned the same process token throughout. Both installed packages matched the local test hashes after every installation. A final check found neither package, the launcher was visible and SELinux remained enforcing. This tests one observed interleaving. The stale-metadata control above still applies.
