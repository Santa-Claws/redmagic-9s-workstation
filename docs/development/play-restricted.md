# Restricted Android 16 compatibility build

**Host testing only.** The original phone build and its OTA keys stay outside this process. Both experimental packages remain disabled. No Play code executes on the phone and no permission, SELinux rule, ART exemption or startup service has been added.

## Reproduce

First generate the original 363-file disabled preview and frozen inputs as in [the lab](../../scripts/play-merge/README.md), [graph prerequisites](play-graph.md) and [API replay](play-api-replay.md). PREVIEW always points to the original directory. Use private writable scratch outside the sources. Leave RESTRICTED absent under its private parent initially.

```sh
p=scripts/play-merge
python3 -IB "$p/api-replay/restricted_test.py" "$SOURCE" "$PREVIEW" "$SCRATCH"
python3 -IB "$p/api-replay/materialize.py" "$SOURCE" "$PREVIEW" "$RESTRICTED" --restricted
python3 -IB "$p/api-replay/materialize.py" "$SOURCE" "$PREVIEW" "$RESTRICTED" --restricted --verify-only
python3 -IB "$p/graph/run.py" "$SOURCE" "$PREVIEW" "$XML" "$GRAPH_SCRATCH" --restricted --run
```

Set GRAPH_OUT to the new graph's out directory and preserve its parent. Run the read-only rule audit and isolated replay.

```sh
python3 -IB "$p/hidden-check/audit.py" "$SOURCE" "$STOCK_OUT" "$RESTRICTED" --graph-out "$GRAPH_OUT"
python3 -IB "$p/api-replay/replay.py" "$SOURCE" "$PREVIEW" "$XML" \
    "$STOCK_OUT" "$GRAPH_OUT" "$SCRATCH" --restricted --run
```

Omit --restricted only for the internal profile in materialize.py. With graph/run.py and replay.py, select --internal explicitly for that profile. The original disabled preview remains the negative control.

## How the source changes

1. Verify the original overlay and derive the [343-file internal profile](play-api-replay.md).
2. Remove the [client library loader, callbacks and foreground execution changes](play-platform-hooks.md). Keep the original BinderProxy, PendingIntent, BroadcastOptions and PowerExemptionManager. This avoids a relaxed pending intent check even while compatibility is off. Background messaging and retry behavior will need separate testing.
3. Require four [scope validation changes](play-scope-codecs.md) to be disjoint from the fifteen framework edits. Reject overlap, missing files, input drift or unexpected output. Invalid edits retain the previous grants, so an eventual editor must reload state on failure. Identity and provider checks are still necessary for every read.
4. Omit byte-identical stock files. The 339-file inventory has SHA-256 `c96f17f10dad0caf4024caabbcec5e2e086bb3d0007c7bb341ff5f5e9b7e1152`. Check the entire output on disk, including its exact contents and missing or extra entries.

## What passed

* Four integration tests, independent drift checks for the two transformations, and 2,901 scope validation and restore assertions.
* The isolated product graph accepted the disabled candidate. All 35 Metalava comparisons matched the frozen build across public (9), system (9), module library (9) and test (8) outputs. Existing diagnostics included 357, 458, 457 and 467 location shifts respectively, each checked against matching source. No API baselines were rewritten.
* The restricted pass in compile.sh generates the 339-file tree in disposable scratch. Only the checked resource inputs, AIDL compiler and annotation class are shared with the previous compile. The restricted pass compiles 126 core and location sources, 16 generated sources and 37 system server sources. It produced 955 framework and 168 server classes. It separately checks wiring, Settings and the two disabled app source sets.
* The [hidden API review](play-hidden-api.md#restricted-profile) still flags 15 restricted library links. A matching Android API surface alone cannot validate an app's access to non-SDK members.

### Companion experiment

The integrated compile also runs the [public API substitutions](play-public-companion.md) on a separate copy. A full recompile produced 200 classes, 491 direct stock public links and no direct classified blocked, max-target or unsupported stock member references in that sample. Of 227 stock misses, 42 matched candidate members, one an inherited candidate member, 22 inherited public members and 162 unbundled dependencies. Sixteen platform types remain outside SDK 36. The adapter rejects unprovable install requests and observer calls. This experiment leaves the original disabled sources intact.

## Before any active target

Resolve the ordinary-app build and IPC boundary, [Store declaration and authentication](play-installer-identity.md), [configuration release](play-config-path.md), package updates, signer separation and explicit user prompts. Verify a real candidate boot classpath and hidden API encoding, individual provider decisions, signed policy and SELinux enforcement on a separate test target. A working graph or host compile does not establish a bootable ROM. Keep the daily phone on its installed build.

The [standalone profile](play-standalone.md) removes the client loader and reruns these checks with the stock AIDL generator. Both profiles stay disabled.
