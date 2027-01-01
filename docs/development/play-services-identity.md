# Checking the Play process change against signed packages

The two stable Android 16 selections from the [pinned catalog](play-catalog-checkpoint.md) have different process layouts. The newer selection changes the process in which Play services expects background work. Keep the [service generation](play-process-generation.md) tied to the tested app set. A successful [Binder transaction](play-services-parcels.md) by itself can conceal a protocol mismatch.

| Host test | Play services | Store | Core proximity receiver and location service | Store reschedule receiver |
|---|---:|---:|---|---|
| Historical 1009 | 263234035 | 85312740 | com.google.android.gms.persistent | com.android.vending |
| 1011 | 264032035 | 85354840 | com.google.android.gms | com.android.vending:background |

## Reproduce

Use the [server test prerequisites](play-sdk-bound-server.md), including the same pinned Android 16 checkout, output, installer preview and offline host test dependencies. Keep the signed catalog files and four version directories under `$CATALOG`, organized as package name then numeric version. Each directory should contain the base and only the English, density, ABI and feature splits in its [reviewed plan](../../scripts/play-merge/sdk-split-plan/test.py). The check neither fetches nor installs packages.

```sh
set -eu
set -- "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" "$CATALOG" "$HOST_DEPS" "$SCRATCH"
python3 -IB scripts/play-merge/sdk-bound-server/test.py "$@"
python3 -IB scripts/play-merge/sdk-bound-server/test.py --generation-1011 "$@"
```

The [1011 preparation](../../scripts/play-merge/services-identity/prepare.py) requires both exact signed-catalog choices and their dependency on at least companion 1011. It checks all 19 copied APKs with the original API 36 verification code, including catalog digests, signing history and package identities. The split inventory has changed. The maps feature now has three native objects per ABI. The Store ABI split has nine ARM64 objects. Its English split contains only the Australian, UK and Indian regional configurations. Each edition has its own expected inventory.

Only the host harness selects an edition. Both isolated compilations use the same identity source within a run. The 1011 variant substitutes exactly two versions and removes the legacy persistent process from the allowed names at build time. No runtime switch or automatic downgrade exists. The Store background receiver is an observation, never an additional eligible caller.

## Results and limits

Each run passed 15 Android 16 host tests. The parser resolved both the proximity broadcast receiver and persistent location service, plus the Store WorkManager reschedule receiver. No Core service or receiver resolved to the old persistent process in the newer run. The host rejected the other edition even with consistent version fields, and the server-side comparison rejected the old process name for the newer edition. The earlier new-install and retained shared-UID checks still passed.

The scratch build matched 53 original system-server classes before instrumentation. Only ActivityManagerService and ProcessRecord changed among those controls. The separate client change left 33 ActivityThread siblings identical. This exercises the parser and simulated bind and finish paths. The process snapshots use test UIDs and package state. APK code never enters the host class path. Neither edition binds a service, authenticates a running companion, installs Play or grants privileges.

Both Store manifests still lack `REQUEST_INSTALL_PACKAGES`. The installer preview rejected an ordinary caller in both editions. [Configuration limits](play-process-generation.md#release-boundary), app updates, Binder lifetime, permission isolation and an actual Android runtime trial remain release blockers.

The [1011 catalog rehearsal](play-catalog-generation.md) checks the same clusters with the signed checkpoint, holder and first-connection behavior. Both installation paths remain blocked.
