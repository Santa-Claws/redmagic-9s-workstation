# Version metadata over SDK-only Binder interfaces

**Disabled host experiment. No Play session can start.** This extends the [Binder parcel test](play-sdk-parcels.md). Five app-local AIDL interfaces and the metadata reader compile against the public API 36 jar. A full sandbox policy remains unsupported. This experiment has no install, signing, device, privilege or network step.

## Replay

From the repository root, use the restricted revision 6 host build and one matching companion build. Set `SCRATCH` to an absolute private directory.

```sh
set -eu
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-config/test.py \
    "$FROZEN" "$STOCK_OUT" "$BUILD" "$1"
```

The runner rebuilds the observer reference and applies the previous source transforms in a temporary directory. Run the earlier parcel test separately for its legacy wire checks. No other stage consumes the sources produced here.

## What crosses the boundary

The original asset contains version limits alongside class and method names, flag overrides and permission-related rules. The experimental reader recognises only the exact 12,128-byte SHA-256-pinned revision 170 asset. It reads at most 12,129 bytes. The recognised digest selects one reviewed pair of numeric limits. There is no parser for arbitrary policy data in this candidate. The host verifies companion version 1009 and its applicable 1008 row from the pinned version map. These values describe the old config and do not recommend installing those versions.

| Bits in one AIDL long | Accepted value |
| --- | --- |
| 63–56 | 0xe1, unsupported policy with metadata schema 1 |
| 55–28 | 245099999, maximum GmsCore version |
| 27–0 | 84459999, maximum Play Store version |

The first byte and both limits must match exactly. The asset revision is implicit in this allowlist and cannot be chosen by the peer. The word is public metadata and authenticates nothing. No nested policy objects, class names, code, permissions, strings, variable-size arrays or generic values cross the config field. Other RPCs and their arguments are outside this claim.

Both `IGms2Gca` and `IGca2Gms` receive new `.CapsV1` descriptors. This deliberately breaks compatibility with parcelable clients. The three config replies and one callback argument change together. The former connect handlers retain package, role, process and file-proxy checks. They return metadata without registering a process, requesting the persistent service or posting the power notification. Both framework connect paths, the Play Store refresh path and the callback reject even a valid metadata word with a security exception. They cannot publish a partial `GmsCompatConfig`. This is a transport test only. Earlier framework initialisation can still have side effects if somebody enables an unfinished variant.

## Startup dependencies in the reviewed source

The restricted `GmsCompat.maybeEnable` is empty and eligibility remains false. The following describes direct reads in the dormant code, without claiming a successful launch.

* `GmsHooks.init` connects and assigns the configuration under the update lock. The legacy parcel creator reads all fields and, when enabled, derives a package-specific `spoofSelfPermissionChecks` set from `spoofSelfPermissionChecksMap`, using an empty set when no entry exists. The permission-check helper assumes that derived set exists.
* `GmcPackageManager.initForceDisabledComponents` looks up the current package in `forceComponentEnabledSettingsMap` in the common initialization path. The map must exist. The package entry can be absent.
* The persistent GmsCore process additionally calls `GmsFlagOverrides.init`, which applies `flags` and `gservicesFlags` immediately. The former must be a map, which may be empty. Null is handled for the latter.
* `PlayStoreHooks.adjustSessionParams` uses `version`, `maxGmsCoreVersion` and `maxPlayStoreVersion` for applicable installer sessions. They cannot substitute for startup policy. Stub lookup, service permission logic and default-flag invalidation have separate callers. This check does not establish which entries a particular Google release needs during startup.

## Checks and remaining blockers

The test compares generated platform and relocated Java across 32 transactions, verifies the new descriptors and scalar encoding, and compiles all five relocated interfaces plus the two reader classes using SDK 36 as both boot classpath and classpath. The earlier shared helper prints its own two-interface check first. Java 8 source and target options allow javac to replace the host boot classpath with the Android jar. The separate full companion and framework caller checks still require platform dependencies.

The host fixture executes the shared codec and framework rejection path. It checks the pinned asset, the exact encoded word, all 64 single-bit mutations, invalid tags, truncated, extended and corrupted assets, and refusal of valid metadata as a policy. It does not exercise cross-process Binder, on-device identity, installation or app startup.

The companion's own DEX drops from nine to six referenced platform types absent from SDK 36. The remaining types are `GmsCompat`, `GosPackageState` and its editor, `AppInfoExt`, `SettingsIntents` and `AswBlockPlayIntegrityApi`. The test pins stock Veridex output with 402 SDK links and 184 invalid links. The partial classpath lacks dependencies, so these counts do not establish runtime compatibility. Retiring the legacy parser in this temporary copy also removes its behavior. A usable port still needs an independently reviewed policy for each required field and a safe startup and rollback design.

The [startup experiment](play-sdk-policy.md) extends the comparison to the pinned flag and component data. Connection requests still fail closed.

The [offline policy comparison](play-local-policy.md) identifies the compatibility rules that could mask denied operations. All remain disabled.
