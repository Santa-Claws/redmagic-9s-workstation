# Core flag consumption and receiver processes on Android 16

The [offline collector](../../scripts/play-merge/sdk-core-flags/) turns the [v179 word](play-sdk-projection.md) into Android Intent objects in memory. It removes the donor's broadcast and payload log calls, including the dependency on the donor-only Bundle.toStringDeep method. It does not modify the startup overlay. Nothing is sent, applied, installed or added to a ROM.

## Reproduce

Use the [startup inputs](play-sdk-startup.md), the entire joint run containing `build/classes` and `build/tree`, the corresponding donor overlay in `BUILD`, and private mode 0700 scratch outside the inputs and repository. The catalog must include the historical 12-file English Core subset. No network or APK execution is needed.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-core-flags/run.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT" "$BUILD" "$CATALOG" "$CACHE" "$SCRATCH"
```

The runner reuses the signed snapshot, split, holder, parser and dictionary checks. Catalog authentication at its pinned timestamp only establishes provenance. Both historical Core versions exceed the [v179 Store-origin update limit](play-update-policy.md) of 245099999. Our release checks remain separate. This result cannot authorize installation or delivery.

## Historical 1009 collector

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

## Both signed generations

Run the [additional receiver check](../../scripts/play-merge/sdk-core-flags/receivers.py) with the reviewed catalog, both English ARM64 Core clusters, and the [v179 holder cache](play-config-path.md) containing `base.apk` and `gmscompat_config`. The historical collector above remains independent.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-core-flags/receivers.py \
  "$FROZEN" "$STOCK_OUT" "$CATALOG" "$CACHE"
```

| Companion requirement | Core version | Verified APKs | Process for both receivers |
| --- | ---: | ---: | --- |
| 1009 | 263234035 | 12 | `com.google.android.gms.persistent` |
| 1011 | 264032035 | 12 | `com.google.android.gms` |

The helper verifies the signed snapshot, SDK 36 candidate selection, APK digests, signer history, source stamps and split roles. It checks every manifest and follows both process references to `string/common_persistent_process`. Each cluster has one unqualified base definition and no split overrides. The same check finds `bool/sdkLevelIsAtLeast34` resolves to true. Ambiguous resource sets fail. This method covers these exact artifacts without simulating general Android resource selection.

Each action has one enabled, exported receiver. FlagOverrideReceiver requires `com.google.android.gms.permission.PHENOTYPE_OVERRIDE_FLAGS`. GservicesOverrideReceiver requires `com.google.android.providers.gsf.permission.WRITE_GSERVICES` and uses the Boolean resource for enablement and export. Neither permission is requested or granted here.

The signed holder contains both [startup lookup rules](play-services-startup-flags.md) as unconditional false booleans. Only Phenotype uses them. This narrow literal check binds the two keys to the reviewed lookup source. The full parser comparison remains separate. Twelve negative controls rejected changed values, added conditions, wrong permissions, wrong process references and duplicate process definitions in memory.

## Runtime boundary

The donor registers a non-exported listener for unlock and the first commit. No runtime resolution, permission enforcement or delivery was tested. A future disposable build needs verified identity in the [matching main process](play-process-generation.md), normal Android permission checks and a separate account-scope review of the literal user field `*`. Check whether empty arrays actually clear earlier overrides across restarts and permission changes before considering delivery. Keep the partial projection out of global state.
