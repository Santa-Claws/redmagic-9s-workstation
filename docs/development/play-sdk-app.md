# Public SDK build of the disabled companion

**Host result.** The companion's own code now compiles against public Android 16 APIs in both the restricted revision 6 and [standalone revision 7](play-standalone.md) experiments. The [runtime dependency check](play-sdk-runtime.md) still blocks packaging the full UI. There is no deployable Play service or app in this step.

## Rebuild

Use an isolated frozen Android checkout, its matching stock build outputs and the compiled framework experiment with exactly one matching companion output. Set SCRATCH to an absolute private scratch directory. From the repository root, use the following for revision 7.

```sh
set -eu
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
p=scripts/play-merge/sdk-app
python3 -IB "$p/test.py"
TMPDIR="$SCRATCH" python3 -IB "$p/run_sdk.py" \
    "$FROZEN" "$STOCK_OUT" "$BUILD" "$1" --standalone
```

For [revision 6](play-restricted.md), use its own paired inputs and omit `--standalone`. The runner first replays the matching observer, wire and startup checks. It builds the framework side in a separate output. Only the app side uses the public SDK classpath. Replaying the earlier policy variant without this runner continues to check its original hashes.

## Android boundary

* The Java 17 system module comes from SDK 36 core-for-system-modules.jar. Kotlin runs with the JDK classpath disabled. The app has no framework output or patched boot classpath. Inputs include authenticated app dependencies and annotation processing. Synthetic tests reject 18 ambiguous entries or reserved class names, including multi-release shadowing and duplicate classes.
* The [public caller gate](play-sdk-identity.md) replaces both remaining hidden eligibility types. The helper recognizes an ordinary, untrusted caller only inside a suitable Binder transaction. Core and Store roles stay disabled. Local constants identify packages and wire names. They confer no trust. Opening the companion with an ineligible Core no longer launches a browser.
* The [local notification policy](play-sdk-notices.md) is retained. The app drops unsupported Bluetooth and Wi-Fi process diagnostics and the private AppOps check. It keeps caller validation and refuses location redirection. Logging and development flags stay off. The relocated parcel implementation uses public annotations without bundling platform feature flags.

## Evidence and limitations

Both inputs produce the same 218 app DEX definitions. The byte-level DEX archive pin is `9e0666bf1af4d50e78054f2b77938a92b03fc35f68dcd06092efa7bd40025bd0`. The partial classpath Veridex result has 398 SDK links and 168 invalid links. The [linked resource audit](play-sdk-package.md) attributes the remaining external types to 81 library code types, one R type and ten metadata types. These checks alone cannot establish runtime linkage.

The separate dependency pass links 2,757 definitions and catches 26 restricted reflection names, including three invalid entries and a SettingsLib system property lookup. Successful replay means this blocker was reproduced. The build stops short of signing, installation, activation, role assignment and any change to the phone. A smaller UI-free test can separate required protocol dependencies from optional Android UI code. Even a clean static result would still require a trustworthy update path, runtime isolation tests and a working ordinary-app installation flow.
