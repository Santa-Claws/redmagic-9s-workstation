# Persistent Core flag consumption on the host

The [offline collector](../../scripts/play-merge/sdk-core-flags/) turns the [v179 word](play-sdk-projection.md) into Android Intent objects in memory. It removes the donor's broadcast and payload log calls, including the dependency on the donor-only Bundle.toStringDeep method. It does not modify the startup overlay. Nothing is sent, applied, installed or added to a ROM.

## Reproduce

Use the [startup inputs](play-sdk-startup.md), the entire joint run containing `build/classes` and `build/tree`, the corresponding donor overlay in `BUILD`, and private mode 0700 scratch outside the inputs and repository. The catalog must include the historical 12-file English Core subset. No network or APK execution is needed.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-core-flags/run.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT" "$BUILD" "$CATALOG" "$CACHE" "$SCRATCH"
```

The runner reuses the signed snapshot, split, holder, parser and dictionary checks. Catalog authentication at its pinned timestamp only establishes provenance. The checked Core version 263234035 **exceeds the v179 ceiling of 245099999**. This result cannot authorize installation or delivery.

## What ran

In the donor under `frameworks/base/core/java/com/android/internal/gmscompat`, GmsHooks.init installs its config while holding the config update lock. It calls flags/GmsFlagOverrides.init only in the persistent Core process. The disabled joint startup never reaches that call. Here the test invokes the pinned compiled initializer directly on a local ContextWrapper. Receiver registration and broadcast delivery end at that wrapper. The donor Log sink discards messages.

The comparison compiles the two pinned producer sources with a local list sink against the frozen Lineage framework jar, excluding donor Bundle and receiver classes. Both runs use the real projected GmsCompatConfig, GmsFlag predicates and extracted GmsCompat.hasPermission method. The host supplies the app context and GmsHooks.config getter. The projection contains no self-permission exceptions, so the tests exercise checkSelfPermission with synthetic bits only. No package manager or Binder check runs. CoreFlagBatch depends on that test context and does not establish caller trust.

| Donor event | Synthetic grants | Boolean entries | Empty namespaces |
|---|---|---:|---:|
| Initialization | None | 33 | 0 |
| USER_UNLOCKED | Coarse location | 32 | 1 |
| First phenotype COMMITTED | Both | 30 | 2 |
| Second COMMITTED | Contacts | No batch | No batch |
| Explicit refresh | Contacts | 31 | 1 |
| Explicit refresh | None | 33 | 0 |

Both paths passed 110 package-targeted Intent checks each, covering 159 Boolean entries and ten Gservices strings. Each batch contains one Gservices intent and 21 namespace intents. The test verifies payload keys, names, types, values, guards and the literal user field `*`, which does not establish Android user isolation. The collector rejected zero and every single-bit change to the input before any grant query. Each Intent remains mutable even though the returned list is read-only.

## Runtime boundary

Inspection of the authenticated base and splits found a single receiver for each action. The defaults point to `com.google.android.gms.persistent`. FlagOverrideReceiver requires `com.google.android.gms.permission.PHENOTYPE_OVERRIDE_FLAGS`. GservicesOverrideReceiver requires `com.google.android.providers.gsf.permission.WRITE_GSERVICES` and uses the resource sdkLevelIsAtLeast34 for enablement and export. These are manifest declarations. No runtime resolution, permission enforcement or receiver behavior was measured.

The donor registers a non-exported listener for unlock and the first commit, without a grant-change action. The explicit refreshes above call applyOverrides directly. A future isolated target needs a trusted in-range build and a verified persistent-process identity. Test whether empty arrays actually remove previous overrides across permission changes and restarts before considering delivery. Do not grant receiver permissions, apply this partial projection globally or assume the filtered-out values have disappeared.
