# A separate Android 16 startup contract for configuration 179

[Device results](play-sdk-startup-device.md) cover two caller identities and seven holder transitions on one Binder connection.

**Host experiment.** The [original joint build](play-sdk-joint.md) keeps its version 170 contract and cannot use this data. This variant builds a small platform layer and a public SDK counterpart in a private temporary directory. No app startup, provider, installer, system service, permission, filesystem or policy hooks are added to the ROM. Nothing here installs Google software.

## Reproduce

Use Python 3.11 or later with the dependency used by the [catalog verifier](play-config.md). Supply the frozen Lineage tree, matching stock output, completed [joint SDK run](play-sdk-joint.md) containing `build` and `work`, revision 7 standalone host run, reviewed December catalog and the [holder cache](play-sdk-delivery.md). The cache contains the original configuration APK and the exact configuration file. Use a mode 0700 scratch directory outside these inputs and outside this repository.

```sh
python3 -IB scripts/play-merge/sdk-foundation/startup.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT" "$BUILD" "$CATALOG" "$CACHE" "$SCRATCH"
```

The [runner](../../scripts/play-merge/sdk-foundation/startup.py) rebuilds five interfaces against stock and compares the 20 original class files byte for byte. It changes only the descriptors of IGms2Gca and IGca2Gms for this experiment. The names include a new protocol version and the full reviewed configuration SHA-256. The other three interfaces remain unchanged. The platform generator includes transaction names. Its output after removing that instrumentation matches the SDK caller. The companion moves types to an app-local namespace while retaining the exact wire identities. All 32 generated transactions matched. Eight mismatched descriptors were rejected by the source comparisons.

## What the data means

The [snapshot reader](play-sdk-delivery.md) authenticates an installed configuration and checks whether it changed during the read. The new [encoder](../../scripts/play-merge/sdk-foundation/dictionary.py) only returns a fixed word after a successful read. It carries no package name, account information, arbitrary flag name or executable data from a caller. The receiver accepts exactly one 64-bit value. This is a dictionary index with fixed fields, never a credential. Any process can copy it. A real entry point still requires independent caller checks, a trusted transport and a rule for removal or replacement after reading.

The low 47 bits encode the 33 Boolean values, three two-bit permission conditions, two service strings and six disabled components. The remaining 17 bits identify the layout. Full asset authentication happens independently. The decoder keeps the FIDO default and version limits local. It has no field for method stubs, self-permission substitutions or broker exceptions. The strict reference parser reads those sections for comparison only. No permission or other simulated response is applied.

## Evidence and limits

* Both the original layout and the version 179 layout passed their own shape checks. Crossed layouts and an unknown version failed.
* The host compared every included key and value in all 21 namespaces against the authenticated parser. The nested maps and default list rejected modification. All 64 single-bit changes, zero and the older word were refused.
* The authenticated holder checks passed before and after adding the encoder. The second run tested 83 delivery rejections including removal, substitution and wrong Owner. The parser also ran its six original rejection controls. These are synthetic package states.
* The platform build produced 22 classes. The public SDK caller produced 22 and the companion side 28. This covers linkage and transaction agreement. It leaves real package lifecycle, runtime identity, concurrent updates, Store installation and login open.

The [release checks](play-update-policy.md) remain closed. The signed catalog and configuration are historical fixtures. The [first-install check](play-sdk-split-plan.md) found separate app installation and consent requirements. A successful startup test does not authorize a Play release or raise the local limits.
