# Self-only component trial

This API 36 app applies a fixed six-row projection to its **own inert services only**. No installed Google package is needed or queried. The signed config 179 asset is the sole runtime policy input. All six reviewed Core rules must match exactly. A fixed index maps each source row to a local service name. The target package and class names never come from the config or an intent.

## Reproduce privately

Use the [holder parser](../sdk-holder-parser/) inputs, plus the full signed [historical Core and Store subset](../../../docs/development/play-config.md) in the catalog directory. Use a private scratch directory, the original frozen checkout and matching stock host tools. The builder needs Python with cryptography. It does not fetch or install anything.

```sh
umask 077
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-components/build.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT7" "$CATALOG" "$CACHE" "$SCRATCH/trial.apk"
```

Unsigned SHA-256 is `678de1d5bcb6520d35fd63c7b284fd63ecefd831e08654454db7e75f385a587d`. Repeat with a new output and compare before signing. The build first reproduces the pinned parser app. It reuses its authenticated asset and adapted parser sources. The [APK audit](../play-apks.py) checks catalog hashes, v3 signatures, source stamps, signer histories and splits. The build inspects every Core 263234035 manifest without loading Google code. All six service declarations occur once in the base. GestureExchangeService defaults to disabled. PersistentListenerService and the four update services default to enabled. Only these defaults carry over to the trial. Every local service is nonexported and none is started.

The host test exercises the actual projection with the existing parser collection adapters. It rejects 21 cases covering each missing, substituted and enabled row, an extra row and both out-of-range indices. The APK build checks public SDK links, DEX, manifest, payload, alignment and final digest. The stock companion still rejects 179 at its embedded entry point. This trial retains the parser adaptation and does not affect the release gate.

## Optional Android check

Use a clean Owner test installation only. Verify the package is absent beforehand. Use a disposable non-platform signer, verify the signed artifact and installed copy separately, and remove only that test installation afterward. The app checks one current signer with no rotation, the ordinary Owner UID, no shared UID declaration, its own package inventory and the six local service identities. Its own test signer is intentionally not a trusted Google or companion identity. No permissions are requested.

Set `p=org.redmagicworkstation.componenttrial`. On a single authorized test transport, explicitly start `adb shell am start -W --user 0 -n "$p/.Run" -a "$p.RUN"` or substitute `"$p.RESTORE"` for the action. Wait up to 15 seconds for the activity label or the `COMPONENT_TRIAL` line from `adb shell dumpsys activity "$p/.Run"`. Force-stop just the test app between each step. An external caller can trigger either fixed self-test, with no caller-selected targets or data.

| Action | Expected result | Explicitly disabled | Effective enabled |
| --- | --- | ---: | ---: |
| RESTORE on fresh install | DEFAULT | 0 | 5 |
| RUN | APPLIED | 6 | 0 |
| RUN after restart | REPEATED | 6 | 0 |
| RESTORE | RESTORED | 0 | 5 |
| RESTORE after restart | DEFAULT | 0 | 5 |

The worker uses a single public PackageManager batch with DONT_KILL_APP and SYNCHRONOUS. It cross-checks explicit states and both full and enabled-only service lists. A partial state, foreign entry, unknown result, timeout or failure stops the trial. Uninstalling this disposable app also removes its overrides. No general reset or permission changes are needed.

**Limits.** This tests self-managed component states. It cannot stop independent subsequent re-enables. Upstream GmcPackageManager also intercepts later single and batch writes. This trial contains no such hook, no privileged permission, no Core startup path, no system updater changes and no support for running Play. It cannot establish a crash fix or device compatibility.

## Device result

On a RedMagic 9S Pro running the project LineageOS 23.2 build with SELinux enforcing, all five stages above passed in order. Each stage ran in a fresh process. Five inert services began enabled. After the batch, all six had an explicit disabled state and none were enabled. Repeating after restart preserved that result. Restoring every entry to its manifest default returned to five enabled, verified again after restart.

The installed APK matched the locally verified test signature and payload. The disposable package was uninstalled and checked absent. Neither Core nor Play Store was installed. No Android service or Google updater was modified. This tests public API behavior for a package managing itself, without an early process hook.
