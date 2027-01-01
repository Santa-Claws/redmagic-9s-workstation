# SDK 36 protocol experiment

Use the [joint framework check](play-sdk-joint.md) to test the current disabled framework and server in addition to this protocol experiment.

**Host checks passed on the restricted and standalone source trees. Play remains disabled.** The Android 16 companion can now link its protocol code and Kotlin dependencies without any of the configuration UI libraries. Use this result when testing Binder and configuration changes. Continue to use the [full UI replay](play-sdk-app.md) when testing Settings or configuration screens.

The [provider trial](play-sdk-provider.md) tests a separate, permission-free implementation of the initial call on a real device.

## Reproduce

Set `FROZEN` to the reviewed read-only Android checkout, `STOCK_OUT` to its matching stock output, `BUILD` to the [standalone revision 7 build](play-standalone.md) and `SCRATCH` to a private temporary directory. Use absolute paths. Run from the repository root.

```sh
set -eu
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
p=scripts/play-merge/sdk-core
python3 -IB "$p/test.py"
TMPDIR="$SCRATCH" python3 -IB "$p/run_core.py" \
    "$FROZEN" "$STOCK_OUT" "$BUILD" "$1" --standalone
```

For [revision 6](play-restricted.md), supply its own matching framework and companion inputs and omit `--standalone`. The runner rebuilds the reference first. Temporary source changes stay in scratch. Neither the original input nor the phone is modified.

## Evidence

| Check | Result on both revisions |
| --- | --- |
| App compilation | SDK 36, annotation stubs and Kotlin standard library. No platform classpath, AndroidX UI, reflection library or Kotlin serialization compiler plugin |
| Resources | 27 strings, 3 drawables with public Android tint and the pinned config asset |
| DEX | 155 app definitions plus 79 Kotlin definitions. Merged classes.dex is 215,940 bytes |
| Direct references | TraceReferences succeeds both before and after merging. All 406 direct SDK entries appear in the Lineage public API flags |
| Inheritance | 13 additional references resolve to public signatures through SDK 36 parents. The check reads the hierarchy from the SDK jar and verifies the exact field or method descriptor |
| Reflection | Veridex reports only the public integer field `Build.VERSION.SDK_INT`. This static tool cannot rule out every runtime lookup |
| Guard tests | 434 changes to membership, declaring classes, signatures, flags and reflection were rejected |

Veridex labels 38 links invalid in the app-only pass, where the Kotlin definitions are absent. Always check the merged pass. Thirteen inherited references remain labeled invalid by that tool. Five use BaseBundle, one uses Throwable through AndroidException and Exception, and seven use ComponentInfo or PackageItemInfo. A new owner, unknown member or changed DEX fails the replay. The merged DEX zip has SHA-256 `0f4f5b467bb6e895004ef8e59022139acf426bd293efcb245e9cd01fad24dee1`.

## Deliberate limits

This subset drops ten configuration and navigation sources and the foreground notification’s Settings action. The RCS configuration entry checks the caller’s role and then refuses the request. The [full build](play-sdk-runtime.md) still reproduces 26 restricted reflective names. Its UI dependencies cannot be added back on the strength of this narrower result.

The resource shell is disabled and has no code, permissions or components. The DEX stays separate. No package is signed, installed or assigned any role. The [metadata codec](play-sdk-config.md) still rejects version metadata as a complete policy. A reviewed manifest, authenticated config delivery, real process and lifecycle tests, trusted upgrades and the ordinary Store install flow remain prerequisites for use.

The [offline policy comparison](play-local-policy.md) identifies the compatibility rules that could mask denied operations. All remain disabled.

The [two-UID protocol test](../../scripts/play-merge/sdk-protocol-trial/) passed on Android 16 at first launch and after stopping both processes. It exercised the restricted client's real synchronous Binder methods. The Play role stayed disabled.

The [offline holder check](../../scripts/play-merge/sdk-holder/) also passed twice. It tests the signed input before the companion would parse it.

The [three-app relay test](../../scripts/play-merge/sdk-protocol-relay/) also passed twice with the same receiver. The original client retained its access. An unrelated same-signer app and a private isolated process both failed to use its forwarded handle.
