# A disabled Android 16 framework with a separate SDK companion

**Host experiment.** The framework and companion agree on five interfaces and 32 transactions. Neither half can enable Play. Keep this source set out of a daily ROM.

The [SDK experiment](play-sdk-core.md) used a reference framework while testing a restricted companion. That could hide dependencies on classes supplied by the earlier port. This check creates a new source tree from two pinned inputs. It compiles framework and server against the frozen platform, without the reference classes or generated bridge stubs. The [unsigned companion](play-sdk-inert.md) is built separately and has no registered components.

The [version 179 experiment](play-sdk-startup.md) builds the interface layer with a different dictionary and descriptor pair. Keep the two builds separate.

## Isolating the interface build

After generating the private joint directory below, extract the platform IPC contracts into a new directory. The last input is the directory containing both `build` and `work`.

```sh
python3 -IB scripts/play-merge/sdk-foundation/run.py \
    "$FROZEN" "$STOCK_OUT" "$SCRATCH/joint" --out "$SCRATCH/interfaces"
```

This build extracted just five AIDL files from the verified joint tree, regenerated their Java sources against the stock declarations and compiled against the stock framework alone. All 32 transactions matched the companion. Eight mutations were rejected. The 20 output class files matched the larger build byte for byte. The standalone artifacts exclude all changes to existing stock classes, parcel layouts, settings and boot paths. No package, server, provider or registration is installed.

These files describe the historical startup protocol with policy 170. Its descriptor and data do not authorize an installed policy 179 or any live Play request. Keep both profiles separate. Use the standalone result as a comparison point for new development. The larger experimental layer below is retained for reproducing regressions.

## Compatibility fixes

- Restore the three stock `Settings.*.getPublicSettings` entry points and their private helper. The first import removed code that SettingsProvider uses during startup. Apply the guarded additions to the exact stock source.
- Append the new Binder methods. Inserting them before existing calls moved `requestHandoffActivityData` and eleven installer transaction numbers.
- Leave Zygote, resources, SettingsProvider, ExternalStorageProvider, SystemServer registration, the old app and unrelated app hardening settings out of this layer.
- Remove the old Binder override path and the live RPC provider connection. No config callback, death handler or companion reference is installed at startup. Keep ordinary content observer cleanup outside the disabled branch.

## Reproduce

Use absolute paths to the same frozen tree, stock outputs and [standalone build](play-standalone.md) as the SDK experiment. Set `SCRATCH` to an owner-only directory outside those inputs and the checkout. The new result directory must be absent.

```sh
set -eu
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
tools=scripts/play-merge
TMPDIR="$SCRATCH" python3 -IB "$tools/sdk-joint/run.py" \
    "$FROZEN" "$STOCK_OUT" "$BUILD" "$1" --out "$SCRATCH/joint"
JOINT="$SCRATCH/joint/build"
python3 -IB "$tools/sdk-joint-hidden/check.py" \
    "$FROZEN" "$STOCK_OUT" "$JOINT" "$SCRATCH"
```

Run without `--out` to discard the result after the first check. The joint build lives under `build/`. The sibling `ref/` and `work/` directories support the earlier protocol replay. Never combine their class files with the new build.

## What passed

The 169-file layer includes tests and sources in other Android modules. The main Java compilation covers 111 framework and location sources, 13 generated sources from 12 AIDL inputs, and 37 server sources. The frozen framework supplies its resource classes. The outputs contain 880 framework and location classes together, plus 168 server classes. Keep all 25 location classes, including 24 replacements, in their separate Android module for DEX checks. The protocol comparison accounts for the exact interface relocation and descriptor, checks transaction names and numbers, and rejects eight deliberate mismatches.

The [compiled compatibility audit](play-sdk-joint-hidden.md) preserved all 322 previously assigned transactions in three modified interfaces. The nine additions follow the stock transactions. All 939 scoped hidden API annotation records matched. The check also disassembles entry points to confirm disabled behavior. The [D8 and boot class path replay](play-sdk-joint-dex.md) reproduced all seven stock DEX streams and resolved the newly referenced members by descriptor. The [installed configuration reader](play-sdk-delivery.md) remains a separate experiment.

A [separate compilation of six other shipped sources](play-sdk-joint-extra.md) matched the non-private descriptors of 122 classes and six static initializers. Two Java test call sites compiled and four Kotlin exclusions resolved. Android did not run the platform test suites.

These checks leave the shipped framework unchanged. They do not establish that every Android service, provider, existing parcel format or app behaves as before. The layer still touches package management, telephony and media. In particular, a location allowlist change performs work outside the disabled hook. Remove unrelated changes, verify final DEX and boot behavior, and review the installation and update path before considering activation.

## Run the Soong and Metalava comparison

Use the same private inputs as the [standalone profile](play-standalone.md). Set `PREVIEW` to the verified 363-file disabled preview and `XML` to the frozen manifest. Choose separate existing mode 0700 directories for the graph and replay outside the repository, all inputs and each other. Allow about 12 GiB of temporary storage for graph generation. Run as an ordinary user.

```sh
python3 -IB "$tools/graph/run.py" "$FROZEN" "$PREVIEW" "$XML" "$GRAPH_SCRATCH" --joint "$JOINT" --run
# Use the new graph child printed by that run.
GRAPH_OUT="$GRAPH_SCRATCH/$GRAPH_CHILD/out"
python3 -IB "$tools/api-replay/replay.py" "$FROZEN" "$PREVIEW" "$XML" "$STOCK_OUT" \
    "$GRAPH_OUT" "$REPLAY_SCRATCH" --joint "$JOINT" --run
```

The older preview remains a checked prerequisite. Only the separate 169-file framework layer is mounted over stock for this profile. Seven negative checks rejected overlapping paths in either direction, a changed file, a missing file, a symlink, an extra source and an overly permissive build directory. The original tree passed again after each group of checks.

All four non-updatable Metalava modules retained stock commands, generated inputs, flags and ordering of retained sources. Each gained 23 Java response entries, eight AIDL sources and 61 dependency entries. The 35 comparisons matched, including current and removed APIs. Public, system and module-lib each matched nine outputs. Test matched eight. Existing diagnostics moved with matching source lines. The older standalone graph and replay also passed input validation.

Android API checks do not check the wire formats of existing objects. In particular, the disabled layer adds fields to both `ApplicationInfo` and `PackageInstaller.SessionParams` when parceling. Neither belongs in a stock-compatible disabled build.
