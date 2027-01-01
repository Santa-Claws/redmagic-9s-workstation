# Configuration delivery through the Android 16 review service

**Experimental on one RedMagic, with three synthetic package identities.** This joins the [split admission test](play-services-admission.md), [installed holder verifier](play-sdk-delivery.md) and [flag preview](play-services-config-client.md). The real Google apps and GrapheneOS companion never run here. A successful review cannot enable a compatibility hook.

## What crosses the boundary

A target-37 caller with a rotated test certificate and three splits explicitly binds a target-36 test service after checking its stopped state, signing key, installed APK bytes and service identity. Both packages can query one additional synthetic data package. This holder targets 37 and requests no permissions. It carries an authenticated copy of the version 179 data under a separate disposable key. The two negative controls have the same length, name and version. One changes a byte and keeps the signer. The other changes only the signer and corresponding signing material.

The caller authenticates both peers before binding, before requesting and after reading. On connect and again on getConfig, the service checks the caller and runs the [installed snapshot reader](../../scripts/play-merge/services-read-trial/configuration.py) including the parser, private temporary verification copy and recheck. The 64-bit result identifies a single precomputed projection. It is neither the full configuration nor a proof of freshness. The caller checks the Binder envelope, compares both words to the one allowed value and closes the session. The listener can then preview two Gservices entries and 33 phenotype flags in memory. No location or contacts permissions are requested. No values are published.

## Build

Use the [review service inputs](play-services-read-trial.md) and the private prepared directory from [configuration delivery](play-sdk-delivery.md) containing the pinned 179 file, PinnedHolder.java, GmsCompatConfigParser.java, Snapshot.java and Caps.java. Keep all generated APKs and configuration data private.

```sh
umask 077
trial=$(mktemp -d "$SCRATCH/read.XXXXXXXX")
python3 -IB scripts/play-merge/services-read-trial/build.py --configuration "$DELIVERY" \
    "$FROZEN" "$STOCK_OUT" "$GENERATION_1011" "$trial/apks"
(cd "$trial/apks" && sha256sum -c SHA256SUMS)
```

The builder generates fresh test keys. Use one batch together. Both signed manifest trees are pinned after normalizing only the known-signer certificate. DEX checks include the exact inventory of permission and Play data strings. The code-free APKs have no components, permissions, runtime code or split files. The five builder modes each passed a separate offline rebuild.

## Observed on the RedMagic

A host checked that the intended device was unlocked at Home, running as Owner with SELinux enforcing, and all synthetic names and the test permission were free. It verified installed hashes before trials and before removing packages. The receiver was launched explicitly. Diagnostics used fixed events limited to the test UIDs.

| Case | Service observations | Caller result |
| --- | --- | --- |
| Absent holder | No bind | Rejected |
| Foreign signer with correct data | No bind | Rejected |
| Trusted key with changed data | No bind | Rejected |
| Replace with correct signed holder | Two authenticated reads, unbind | Preview 33 and 2 |
| Alter final reply | Both reads, unbind | Rejected |
| Simulate changed final identity | Both reads, unbind | Rejected |
| Replace with changed data after success | No bind | Rejected |
| Restore exact holder | Both reads, unbind | Preview 33 and 2 |
| Remove holder after success | No bind | Rejected |

A second run changed the installed holder during a stalled connect. Another case removed it during the same stall. Both rejected after two caller checks and unbound before the delayed worker resumed. Neither emitted a successful authentication, a second transaction, a preview or an additional completion after the worker resumed. The next attempt rejected the changed or missing package. A fresh review succeeded after restoration each time. The client, receiver, holder and temporary permission were absent after both runs.

Package notifications and snapshots cannot make Android package updates atomic. A single timing window provides limited evidence. These cases do not establish every interleaving, removal during an open APK read, trust of real packages, persistent observation, privilege mediation, ordinary Store installation or Google sign-in. Keep the [release checks](play-owner-blockers.md) closed.
