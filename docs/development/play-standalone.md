# Android 16 framework without the GmsCompat client loader

The [SDK app build](play-sdk-app.md) checks the separate companion against this revision.

**Host checks passed. Play remains disabled.** The optional companion is a separate package. The framework no longer loads its client library into other apps. The phone continues to run the original Lineage build.

## Build boundary

Generate the [disabled preview](play-preview.md) and prepare the [graph inputs](play-graph.md) and [API replay](play-api-replay.md). Use the original 363-file preview for PREVIEW. STANDALONE must be a new path under a private scratch directory. The workflow needs no phone, signing keys, Play binaries or writable Android checkout.

```sh
p=scripts/play-merge
python3 -IB "$p/api-replay/materialize.py" "$SOURCE" "$PREVIEW" "$STANDALONE" --standalone
python3 -IB "$p/api-replay/materialize.py" "$SOURCE" "$PREVIEW" "$STANDALONE" --standalone --verify-only
python3 -IB "$p/api-replay/standalone_test.py" "$STANDALONE/tree"
python3 -IB "$p/graph/run.py" "$SOURCE" "$PREVIEW" "$XML" "$GRAPH_SCRATCH" --standalone --run
```

Set GRAPH_OUT to the new graph’s out directory. Keep the sibling narrow/tree directory with it.

```sh
python3 -IB "$p/api-graph/test.py" "$GRAPH_OUT" "$STOCK_OUT" "$SOURCE" "$PREVIEW" --standalone
python3 -IB "$p/hidden-check/audit.py" "$SOURCE" "$STOCK_OUT" "$STANDALONE" --graph-out "$GRAPH_OUT"
python3 -IB "$p/api-replay/replay.py" "$SOURCE" "$PREVIEW" "$XML" "$STOCK_OUT" "$GRAPH_OUT" "$SCRATCH" --standalone --run
```

[compile.sh](../../scripts/play-merge/compile.sh) also runs a disposable compile of both restricted and standalone profiles. The separate [SDK companion tests](play-sdk-package.md) cover different inputs. None of these commands builds a flashable ROM.

## Changes and evidence

* Start with the [339-file restricted overlay](play-restricted.md). Remove 25 library files, its interface and the modified AIDL generator. Drop the required library dependency. Replace the old loader class with a companion trust check. Require an exact inventory of 312 paths with SHA-256 `26906adb529a232dc1e91e89740198513fe85c0bba50c041ce13d1bbf5c5f46e`. Reject references to the removed library.
* Keep the companion signing pin unset. Reject an unexpected UID, shared UID, platform signer, unverified package or untrusted provider. The test exercises the disabled gate once and a synthetic signing identity in 41 cases. The synthetic identity exists only inside the host fixture.
* The compile produced 954 framework and 168 system server classes. The hidden-API comparison checked 791 owners and 38,182 members. All 939 stock annotations were retained. The API replay matched 9 public, 9 system, 9 module-library and 8 test outputs. The 357, 458, 457 and 467 source-location shifts were verified against the original diagnostic text. No baseline was regenerated.
* Six graph checks passed independently for each variant. Each rejects the other variant’s module hashes. The standalone dependency list changes from the restricted graph by removing the two client library sources and adding the trust class. All 2,330 AIDL inputs and the 47 group boundaries stay fixed between variants.

## Limits

A factory-companion trust check does not authorize a regular sideload, even for a package with the expected name. The SDK companion experiment still needs integration, a reviewed privilege-free manifest, safe runtime dependencies and real interoperability testing. No Play API, Store install, account login, notification delivery or permission scope has been demonstrated by the framework replay.
