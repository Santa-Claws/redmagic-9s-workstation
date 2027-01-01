# A compile-only conversion at the disabled startup entry

The [overlay runner](../../scripts/play-merge/sdk-projection-entry/run.py) layers one source change on the [startup insertion check](play-sdk-entry.md). Inside the existing constant-false branch of `StartupEntry.beforeApplication`, it substitutes `Projection.fromWord(endpoint.connect(...));` for `Caps.decode(endpoint.connect(...));`. The result has no recipient. The immutable v179 dictionary is the input to a **partial, mutable** framework value. No conversion class is added to the output. No Android process, service or ROM is modified.

## Reproduce

Use the [startup inputs](play-sdk-startup.md). Supply the entire joint run containing both `work` and `build`, including the six reviewed framework classes under `build/classes`. Use separate mode 0700 scratch outside the inputs and repository.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-projection-entry/run.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT" "$BUILD" "$CATALOG" "$CACHE" "$SCRATCH"
```

The test rebuilds the authenticated dictionary and V2 contracts, repeats the stock startup comparison, then runs the [projection tests](play-sdk-projection.md). It pins the entry, client, projection, replay and dictionary sources and generated v179 decoder. The transform rejects altered input even when the change only opens the gate or replaces the call. Compiling the erased entry without the conversion helper must fail.

## What the host verified

* The Java 21 platform compile uses the reviewed framework classes as dependencies. Every one of the 58 classes, including both no-op entry methods, matched the previous disabled overlay byte for byte. Its 34 ActivityThread classes already match stock. The other 24 classes are experimental additions in that baseline. This layer adds no lookup, package data, permission, retained reference, activation or fallback to it.
* A separate host [witness](../../scripts/play-merge/sdk-projection-entry/Witness.java.in) substitutes a primitive for the IPC expression. Disassembly must show exactly a load, the conversion call, a pop and return. A negative build passing the same value to a test-only `apply` method fails that comparison. The negative build never runs.
* The discard witness uses the platform-compiled conversion helper and the recompiled decoder. The reviewed word completed with no synthetic permission reads or publication to the fake hook. Zero, v170 and all 64 one-bit changes raised `SecurityException`. This witness has no endpoint or caller identity and cannot establish authorization.

Real startup code never executes the witness or even reads the word. This comparison covers a compilation slice, with host substitutes for Android collections and permission state. It establishes neither a live transport nor a complete policy, login or Store compatibility. Publishing the converted object would require a separate design and review.
