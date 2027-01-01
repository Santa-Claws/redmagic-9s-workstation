# First Core flag dispatch on Android 16

**Host only.** The joined 1011 `GmsHooks.java` lines 118–125 connect, call `setConfig` and then invoke `GmsFlagOverrides.init` in Core’s main process. That initializer registers a receiver before applying the initial overrides. This experiment enters at `GmsFlagOverrides.applyOverrides()` using the actual joined dispatcher. It never registers the startup receiver or changes process-wide configuration. Android compatibility stays disabled.

The [one-shot lookup](play-services-startup-flags.md) closes its session before returning a result. Here a private copy of the typed session holds the binding for the original five-second budget, including initial verification. The fixture accepts only Core. It keeps the existing package-change listener and adds an endpoint death watch that survives the short-lived Binder reader. The reader still performs exactly two calls, connect and getConfig.

- A worker checks Owner, peer and installed holder generations before binding, before reading and after the [full signed comparison](play-services-config-full.md). The holder generation uses the same package metadata checks as the reader and includes UID, install and update times and path. It stays local and is cleared on retirement.
- Only the two reviewed, unconditional false booleans for external experiment IDs and backup logging survive in an immutable record. Their compact values must match the typed model. A fresh temporary framework object goes into each synchronous dispatch via a thread-local fixture. There is no permission cache, permission exception, Gservices entry, component policy or settings publication.
- The joined Phenotype and Gservices consumers use the [existing host logging adaptation](play-services-config-client.md). Both send sites are replaced with a local assertion sink. It requires exactly two Phenotype intents with the expected action, package, extra keys, types and values. No Android broadcast is sent. A finally block clears the frame even on failure.
- A simulated repeat signal rechecks all three generations on the worker and reuses the same immutable values. It cannot install another generation or extend the deadline. Death marks the session invalid before posting cleanup to the main thread. A failed check, relevant package event, disconnect, cancellation or timeout retires the state. Re-entry requires a completely new review.

## Replay

Supply the same pinned inputs as [the startup lookup](play-services-startup-flags.md). Use a private empty scratch directory with mode 0700 outside the checkout.

```sh
umask 077
python3 -IB scripts/play-merge/services-initial-state/test.py \
    "$FROZEN" "$SDK_SYSTEM" "$JOINED" "$SESSION_SRC" "$COMPANION_1011" \
    "$DELIVERY" "$CACHE" "$OFFLINE_DEPS" "$PRIVATE_SCRATCH"
```

The inherited SDK 36 compile checks 14 baseline files. The new lifecycle is a separate Android 16 host fixture compiled against joined framework classes. Nine tests passed. They cover successful replay without another Binder read, all three replacement events, death and stale callbacks, expiry, identity drift, rejected reads, an absent holder, a silent holder update, and cancellation with a replay queued.

## Limits

The host verifies the actual signed v179 data archive. The package records, Owner and peer snapshots, Binder transport, binding callbacks and event delivery are simulated. Package checks and Binder liveness cannot provide an atomic lease. A concurrent death may occur during a local calculation. A failed post-check discards that result and no sink has external effects. Metadata continuity alone cannot authenticate replacement bytes. Replay never reads new values.

This establishes bounded consumer behavior only. A real port still needs live trusted identities, a compatible current package set, a reviewed process-specific permission cache for guarded flags, and a lifecycle for settings, updates and real delivery. It does not establish app launch, login, release eligibility or permission to publish overrides.
