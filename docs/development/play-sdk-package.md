# SDK 36 resource and manifest gate

The [SDK app build](play-sdk-app.md) reuses this resource gate on both compiled revisions.

**Host only, disabled.** The test links the real companion resources and configuration into a temporary unsigned resource package. It never includes code, starts an app, changes platform policy or signs an artifact. Passing proves resource compatibility with this SDK and these inputs. It provides no runtime sandbox guarantee.

## Replay

Use the frozen Lineage tree, its stock output and the original restricted revision 6 companion directory from the [notification experiment](play-sdk-notices.md). Give `SCRATCH` an absolute private directory with at least 150 MiB free. Run from the repository root.

```sh
set -eu
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-package/gate.py \
    "$FROZEN" "$STOCK_OUT" "$1"
```

The CLI deletes its scratch directory on exit. The gate pins the SDK jar, host AAPT2, Soong dependency graph, 220 resolved artifacts, original manifest, configuration, 15 resource files and generated identifiers. It reads no shell commands from intermediates. AAPT2 uses only public SDK 36 as its framework input. The 66 actual library resource packages are linked in dependency order, including 57 with an AAR extraction directory. New builds require review before changing pins.

## What was tested

* The original manifest requests broad package visibility, declares Google permissions and a privileged UI permission, and exports components. The gate rejects it and six synthetic mutations covering permissions, components, shared identity, backup, executable code and enablement. A separate exact allowlist admits only a disabled, backup-free, code-free application and its label. AAPT2 adds SDK metadata. The binary manifest dump is pinned, and the payload check verifies the exact configuration and excludes executable or extra top-level entries.
* AAPT2 regenerated the same application `R.java` as the earlier platform link. The 31 library resource namespaces also match their compile jars. Each generated source is pinned. In the stock SettingsLib collapsing toolbar `R.jar`, javap shows zero initialization for both `action_bar` and `content_frame`. The linked values are `0x7f090034` and `0x7f09008f`. The app uses both fields. Runtime packaging needs final linked R classes and must exclude compile-only R jars.
* A separate pinned notification DEX check counted 271 definitions, 84 referenced types supplied by unbundled dependency jars, one unbundled SettingsLib resource type, ten Dalvik metadata types and two unresolved platform types (`GmsCompat` and `AppInfoExt`). This inventory counts descriptors. It cannot prove method availability, reachability, initialization order or complete runtime dependencies.

## Integration

Import `gate` from `scripts/play-merge/sdk-package` in the trusted host runner. Call `gate.verify(frozen, stock, companion, work, candidate / "compat.zip", variant.DEX)` after the existing D8 and Veridex checks. Pass absolute Path objects, the original restricted companion directory and a fresh empty mode-0700 temporary directory owned and cleaned up by the caller. Supply the reviewed ZIP digest from the variant, never a digest computed from the candidate during the test. The optional input is one companion-only D8 ZIP containing classes.dex. It is inspected separately and never combined with the resource package. The function returns a set of unresolved slash-separated type names when this ZIP is supplied. Require an empty set for a public-SDK-only candidate. Without the optional pair it only verifies the resource gate.

## Remaining runtime blockers

The 88 dependency code jars have not been packaged. A constant-pool inspection found that SettingsLibMetadata's `PreferenceSearchIndexablesProvider` references `android.provider.SearchIndexablesProvider` and `android.provider.SearchIndexablesContract`, both absent from public SDK 36. The test pins this witness. Establish which dependencies are reachable and replace or exclude that path before auditing the complete runtime DEX. Check service metadata and provider initialization separately.

Library manifests are inspected and deliberately excluded. Four provider entries reference AndroidX Startup. Initializers cover lifecycle, emoji and profile installation. The profile installer also declares an exported receiver guarded by DUMP. Other entries include a dynamic-receiver permission and window-library declarations. Do not silently merge those entries. Review any necessary declarations individually alongside a future ordinary app manifest, caller authentication and visibility constraints. The current package has no IPC endpoint or entry point.
