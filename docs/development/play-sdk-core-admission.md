# Core launch receipt and provider lookup

An eligible package can have an unavailable provider. A disabled component, a locked Owner and a visibility denial all prevent a useful Core launch observation. The [host trial](../../scripts/play-merge/sdk-core-admission/test.py) joins the [early receipt](play-services-early.md) and [provider projection](play-sdk-core-provider.md) at the point immediately before adding a receipt to the ordinary app-bind reply. Review remains disabled by default. This trial only creates disposable host classes.

## Decision

After the existing package, signing, shared UID and user checks, [OwnerAdmission](../../scripts/play-merge/sdk-core-admission/OwnerAdmission.java) asks the same `Computer` for Core's exact private router component with flags zero and user zero. A missing record or runtime exception leaves the existing reply intact. There is no identity clearing, fallback query or change to permissions. Other packages keep their previous decision and incur zero provider lookups.

Both sides of the projection matter. The returned record must have zero flags and identify the reviewed Owner process, authority, base package and splits. Its source declaration must still carry the single-user flag. The host copy makes the pinned `OwnerRouter.eligible` predicate package-private to check the original and generated state together, including permission fields, component overrides and duplicate declarations. The trial rechecks the captured application, signing and update time before issuing the existing five-field receipt. No provider object or additional field reaches the client.

## Replay

Use the same offline inputs as the 1011 [provider test](play-sdk-core-provider.md), including the authenticated historical catalog, 12 Core 264032035 APKs and seven Store 85354840 APKs. Use a new private scratch directory outside the inputs.

```sh
python3 -IB scripts/play-merge/sdk-core-admission/test.py \
    "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" "$CATALOG" "$HOST_DEPS" "$SCRATCH"
```

The test extracts the frozen Android 16 `ComputerEngine.getProviderInfo`, `updateFlagsForComponent` and `updateFlags`. It runs the component lookup with stock and experimental package generation, including real `PackageStateUtils.isEnabledAndMatches`, parsed declarations and scanned package state. The host substitutes the Binder caller, user service, component and package indexes, cross-user enforcement and visibility outcomes. A proxy supplies the four `Computer` calls. No Google code runs.

All 24 host tests passed. Three additional cases cover disabled review, a stock singleton, the eligible projection, unavailable or filtered lookups, a disabled component, a Store receipt and a mismatched request. They also cover 25 altered records including wrong-user and stale UID, version and path data, a stale component index from a second parse of the same APKs, a declaration already missing the single-user flag and transitions during lookup.

A snapshot can become outdated after the check. The component query cannot establish global authority ownership, authenticate a client, revoke an [old reference](play-sdk-core-retire.md) or detect a replacement indistinguishable in the captured fields. The next integration check should run on the real filtered Binder path with an independent authority lookup and replacement lifecycle. This replay does not build or install services, authorize a release or establish that Google sign-in works.
