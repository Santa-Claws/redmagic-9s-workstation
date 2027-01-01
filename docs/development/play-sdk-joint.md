# A disabled Android 16 framework with a separate SDK companion

**Host experiment.** The framework and companion agree on five interfaces and 32 transactions. Neither half can enable Play. Keep this source set out of a daily ROM.

The [SDK experiment](play-sdk-core.md) used a reference framework while testing a restricted companion. That could hide dependencies on classes supplied by the earlier port. This check creates a new source tree from two pinned inputs. It compiles framework and server against the frozen platform, without the reference classes or generated bridge stubs. The [unsigned companion](play-sdk-inert.md) is built separately and has no registered components.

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

The 169-file layer includes tests and sources in other Android modules. The main Java compilation covers 111 framework and location sources, 13 generated sources from 12 AIDL inputs, and 37 server sources. The frozen framework supplies its resource classes. The outputs contain 880 framework and location classes together, plus 168 server classes. Keep the 24 location classes in their separate Android module for DEX checks. The protocol comparison accounts for the exact interface relocation and descriptor, checks transaction names and numbers, and rejects eight deliberate mismatches.

The [compiled compatibility audit](play-sdk-joint-hidden.md) preserved all 322 previously assigned transactions in three modified interfaces. The nine additions follow the stock transactions. All 939 scoped hidden API annotation records matched. The check also disassembles entry points to confirm disabled behavior. The [installed configuration reader](play-sdk-delivery.md) remains a separate experiment.

A [separate compilation of six other shipped sources](play-sdk-joint-extra.md) matched the non-private descriptors of 122 classes and six static initializers. Two Java test call sites compiled and four Kotlin exclusions resolved. Android did not run the platform test suites.

These checks leave the shipped framework unchanged. They do not establish that every Android service, provider, existing parcel format or app behaves as before. The layer still touches package management, telephony and media. In particular, a location allowlist change performs work outside the disabled hook. Remove unrelated changes, verify final DEX and boot behavior, and review the installation and update path before considering activation.
