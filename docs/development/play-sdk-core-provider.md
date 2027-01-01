# A private Core router in Owner

**Offline prototype.** The Android 16 package scan preserves the single-user bit. With cross-user permission denied, the stock singleton decision throws. For one reviewed version, returning private, per-user metadata instead let all three tested selection paths reach the local decision. This has no effect on the installed ROM. The trial never starts Play services.

## What changes

[OwnerRouter](../../scripts/play-merge/sdk-core-provider/OwnerRouter.java) defaults to disabled. The [trial](../../scripts/play-merge/sdk-core-provider/test.py) works on a temporary copy of LineageOS 23.2 `PackageInfoUtils`. It compares disabled method bytecode, ignoring constant pool slot numbers and disassembler padding. A separate, renamed test class turns on a single call just before returning the fresh provider record.

Only the private `com.google.android.chimera.router.singleton` authority on signed Core 264032035 can qualify. Checks cover the main process, UID, version, split paths, signing history in both package views, ordinary install state, exact provider declaration and its membership in that package. An absent, stopped, overridden, disabled or inconsistent Owner state keeps the stock behavior. The trial checks package state for a shared UID. The broader [server comparison](play-sdk-bound-server.md) also inspects all active, disabled and shared package maps outside this method.

The only assignment clears `FLAG_SINGLE_USER` on the new record. The provider stays unexported. The shared parsed declaration and `ApplicationInfo` are unchanged. The trial grants no permission and leaves Android’s [cross-user restrictions](https://source.android.com/docs/devices/admin/multiuser-apps) and [URI grant checks](https://developer.android.com/guide/topics/manifest/provider-element) in place. See [why app initialization is too late](play-sdk-core-init.md) and [the independent client and server paths](play-sdk-core-lookup.md).

## Evidence

| Case | Observed in the Android 16 host |
| --- | --- |
| Ordinary package scan | Parsed the verified APK cluster without running its code. `ScanPackageUtils.applyPolicy` with flags zero, null platform package and no system update left the private provider enabled with only flag 0x40000000. |
| Authority lookup and process query | Both records reached the local decision with a denying permission service. The original record still produced a security exception. The projected record also survived a Parcel round trip. |
| Unlock and direct boot | The unlock query returned 42 providers. Only the router flag changed among the fields compared. A direct-boot-aware-only package query omitted it. |
| Identity drift | Wrong signer, truncated signing history, different UID or version, a stale provider registry and unexpected declaration fields all kept stock metadata. |
| User and component state | The other synthetic user kept the original flag. Explicit enable and disable overrides both prevented adaptation. The disabled router was absent from the ordinary package list. |
| Older Core 263234035 | The separate persistent process retained the single-user flag and expected denial. |
| Previous copies | A previously issued local copy stayed local when later queries became ineligible. Recheck after a clean process start. |

## Reproduce

Use the [server fixture inputs](play-sdk-bound-server.md) and a private empty scratch directory outside all inputs. The tests generate no installable system image.

```sh
python3 -IB scripts/play-merge/sdk-core-provider/test.py \
    "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" "$CATALOG" "$HOST_DEPS" "$SCRATCH"
python3 -IB scripts/play-merge/sdk-core-provider/test.py --historical \
    "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" "$CATALOG" "$HOST_DEPS" "$SCRATCH"
```

The current fixture adds six cases to the 15 prior Android host tests. The historical run adds one. The test uses the pinned generated Lineage package flags, the Android 16 host's scan implementation and the frozen provider registration, process lookup, authority lookup and singleton method bodies. A synthetic package table, user list, component-name index and denying UID permission service replace live services. The index omits intent matching. Package visibility, concurrent state changes, caller authorization through Binder, production SELinux and actual client startup remain separate checks.

Before integrating, test against a running disposable system server, including removal, replacement, direct boot, visibility and stale clients. The signed cluster represents a fixed language and ABI snapshot. Do not expand eligibility by name alone. This experiment cannot authorize a ROM installation or login.

## ARM64 comparison

Use the [stock guest inputs](play-services-arm-pm.md). Run as an unprivileged user with a private scratch directory outside all inputs.

```sh
python3 -IB scripts/play-merge/sdk-core-provider/guest/test.py \
    "$FROZEN" "$STOCK_OUT" "$CATALOG" "$SCRATCH"
```

A separate pinned DEX repeats the signed 264032035 cluster scan in the offline Android 16 ART guest. It then exercises both implementations with the same parsed package and synthetic user snapshots. Android denied the stock singleton decision. The direct lookup and both 42-entry lists reached the local decision with the preview enabled. Each list changed one provider. The comparison checks every serialized byte, with one accommodation for independent generation. The fixture temporarily aligns ApplicationInfo.createTimestamp during serialization and restores it immediately. The only remaining difference is the single-user bit in the router's flags. A second check decodes both native Parcels, restores that bit on a detached copy and compares them again.

A disabled component can still have a generated record in a direct internal lookup. The trial preserved the stock flag on that record and the ordinary package list omitted it. The second synthetic user, a stopped package and an unexpected long version all retained stock behavior. The runner rejected 14 missing or duplicated trace markers. The [independent stock compatibility check](play-services-arm-compat.md) covers the library decision made during package scanning.

The guest uses actual Android package parsing, signing checks, scan policy, package generation and native Parcel operations. It still substitutes the user, registry and permission fixtures from the host comparison. It never loads Google code. The [lifetime experiment](play-sdk-core-retire.md) shows why this test cannot promise to revoke an existing provider reference.

## Full services build

With the same inputs as the [single-use launch experiment](play-services-early.md), run the isolated compiler comparison.

```sh
python3 -IB scripts/play-merge/sdk-core-provider/framework.py \
    "$OWNER_LAB" "$SERVICES_SOURCE_RUN" "$JOINED" "$SESSION_SRC" "$DELIVERY"
```

The [replay](../../scripts/play-merge/sdk-core-provider/framework.py) builds a baseline with the earlier source overlay, then compiles all of services.core twice more. In the temporary tree the receipt and provider share one OwnerPackages, one OwnerSnapshot and a single constant switch. The two server entry points are the end of provider generation and the end of the ordinary filtered app-bind reply. This only tests integration at compile time. Eligibility at the two points can still diverge.

Both variants compiled 2,086 ordinary sources and 517 generated sources with the stock processors. Of 7,200 baseline classes, 7,198 remained byte-identical. The two affected classes were PackageManagerHooks and PackageInfoUtils, plus four new helper classes. Keeping the experimental call on an existing line avoids changing debug line numbers for an unrelated nested class. With review off, both affected disassemblies match after normalizing constant-pool indices and their padding. With review enabled in scratch, each hook appears exactly once after its expected stock operation. No boot image, signing, install or app activation is part of this test.
