# Client checks for the disabled 1011 service

**Closed by default.** [ReviewPeer](../../scripts/play-merge/services-peer/ReviewPeer.java) implements `ReviewSession.Checks`. Its service certificate and APK pins are empty and the expected size is zero. It rejects before any package lookups or binding. The [inert SDK manifest](../../scripts/play-merge/services-sdk/AndroidManifest.xml) has two disabled, unexported services and no version 1011. It does not meet the hypothetical service contract. This work adds no entry point or signer.

A client could supply `new ReviewPeer()` as the third argument to `ReviewSession`. That session compares the private generation before binding, at connection and after reading. Each worker snapshot would combine the existing [OwnerCaller](play-services-owner.md) check with the following observations.

* Resolve exactly `org.redmagicworkstation.inert1011/app.grapheneos.gmscompat.GmsCompatService`. Compare the package's service list, including disabled entries, to the explicit component lookup. Require a single exported, enabled service in the ordinary package process with no special flags, permission or foreground type. The test contract requires version 1011, SDK 36, code, no backup, and no stopped flag. Query the current [stopped state](play-services-admission.md) before and after inspection.
* Require the independent, no-code `app.grapheneos.gmscompat.config` v179 holder. A stopped holder is acceptable because only its bytes are read. Its certificate, exact APK SHA-256 and length match the [pinned holder](../../scripts/play-merge/sdk-holder/PinnedHolder.java). No config values are parsed here.
* Require distinct ordinary Owner UIDs, one package per UID as visible to this client, consistent UID names, no shared ID, no splits, no declared or requested permissions, and no other visible components. Check the installed current signer and scheme without rotation. Read bounded APK bytes from the canonical PM base paths and compare whole-file digests. Return a digest combining the local generation with both UIDs, paths and installation/update times. Never persist or expose it.

## Offline reproduction

Use the retained [SDK service](play-services-sdk.md) build's generated `caller/` parent as `BUILD`, its prepared directory containing `Caps.java` as `DELIVERY`, and the holder cache containing the signed v179 `base.apk`. The harness pins the generated interfaces, SDK Java modules, staging code, holder, and resulting disabled DEX. It does not execute APK code.

```sh
mkdir -m 700 -p "$SCRATCH"
python3 -IB scripts/play-merge/services-peer/test.py "$FROZEN" "$JOINT/work" \
    "$BUILD" "$DELIVERY" "$CACHE" "$HOST_DEPS" "$SCRATCH"
```

The seven-source SDK 36 client passed D8 and TraceReferences with 31 classes. Six Android 16 host tests covered the closed adapter, a stable synthetic comparison, generation changes, and 38 refusals including conflicting service records, added permissions, shared UIDs, signer mismatch and altered same-length bytes. The positive copy substitutes the local result, PM lookup and synthetic service pins in temporary host Java only. Its service bytes are a marker. The holder bytes and public certificate are real. The pinned SDK apksigner verifies them offline because the host runtime cannot emulate Android's incremental file descriptor verification. PackageInfo and service metadata are constructed for the tests.

## Remaining blockers

A reviewed service implementation and signer are absent. Exporting a service without a manifest permission would require independent server-side authentication of every Binder caller and review of the binding surface. The client needs package visibility and readable APK paths, neither established for stock Core or Store. Public PM checks cannot enumerate invisible packages reliably, prove which process hosts a returned Binder, or make package replacement atomic. A cached or racing observation can be stale. The snapshot is an additional refusal check only. It supplies no trust for installing, refreshing or activating Play, and says nothing about live service usability.
