# Android 16 startup insertion check

This host-only check tests a possible insertion point in the frozen Lineage framework. **The compiler discards both the call and its body.** No code runs on app launch. The experiment creates no provider, callback, policy, permission, installation artifact or switch to enable the hook.

## Reproduce

Use the [v179 startup inputs](play-sdk-startup.md) and a private, empty, mode 0700 scratch directory. Run from the repository root.

```sh
python3 -IB scripts/play-merge/sdk-entry/run.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT" "$BUILD" "$CATALOG" "$CACHE" "$SCRATCH"
```

The [runner](../../scripts/play-merge/sdk-entry/run.py) first rebuilds the authenticated v179 dictionary and both sides of the IPC contract. The framework comparison uses stock jars, the legacy core platform stubs, Java 21 and freshly generated platform sources. It never uses the joint build's class files as a replacement framework.

## Checks

* In a private copy of `frameworks/base/core/java/android/app/ActivityThread.java`, two comment lines immediately before `makeApplicationInner` in `handleBindApplication` become a constant-false call. This preserves the original line numbers. The hidden [entry](../../scripts/play-merge/sdk-entry/StartupEntry.java.in) type-checks `connect` and `Caps.decode` behind a second constant-false branch. Changing the called method to a nonexistent one must fail compilation.
* Both the pristine recompile and candidate match all 34 original class files from Soong's `javac/framework.jar1` byte for byte, including nested classes, signatures, exception tables and debug metadata. None references the bridge. Its public method disassembles to a single return.
* The 34-class subsets produce identical 177,456-byte DEX payloads under the pinned D8 release settings for API 36. A separate D8 run includes all 57 inputs and checks for the added descriptors. The 22 contract and dictionary classes plus the entry are new and therefore change the combined output.

## Boundaries

This is an isolated compiler and linkage check. It does not establish boot class path compatibility, hidden API flags, Soong packaging, ART verification, bootability, Binder behavior or real Play functionality. The exact comparison targets the compiler shard before later framework processing. An app bundling the same class names could resolve platform classes first on a modified build.

The selected line precedes app attachment, provider setup and application creation callbacks. Earlier class loading and `AppComponentFactory` may already have run. Disk writes are temporarily allowed there. Introducing live IPC would require a separate design to avoid blocking the main thread or reentering startup. The two null arguments deliberately supply no endpoint or callback. The signed synthetic trial cannot authenticate a separately signed publisher. Real discovery, caller and endpoint trust, consent, replacement and revocation, Core-specific startup and any use of the decoded data remain unresolved.
