# Joint framework hidden API and Binder checks

Run from the checkout with the frozen source tree, original Lineage product output and a fresh successful `sdk-joint` build containing `tree`, `classes` and `server`. Choose an existing private scratch directory outside those inputs and the checkout.

```sh
python3 -IB scripts/play-merge/sdk-joint-hidden/check.py \
    "$FROZEN" "$STOCK_OUT" "$JOINT_BUILD" "$PRIVATE_SCRATCH"
```

The check reuses the joint inventory hashes and the stock Soong graph, 26 static lists, flags and annotation pins from [the hidden API audit](../../scripts/play-merge/hidden-check/audit.py). It runs the pinned Lineage `class2nonsdklist` twice over a temporary jar containing only the joint framework classes. Server classes are checked for build identity and excluded from the boot comparison. The sorted report hashes detect candidate drift. The stock reference is unchanged.

## Two regressions caught before deployment

* The initial build altered three `Settings.*.getPublicSettings` descriptors and their private `getPublicSettingsForClass` helper. These are blocked members, so comparing just nonblocked members missed a dependency. Stock SettingsProvider calls the three public methods during static initialization. The check requires the unchanged provider, its three calls and all four original member descriptors.
* Inserting methods mid-interface changed the numeric transaction for `IApplicationThread.requestHandoffActivityData` and eleven `IPackageInstallerSession` methods. Static field descriptors alone cannot detect this. The transaction check rejected the original class files. It compares compiled Stub constants with stock by method name, requires every old number to match and checks for gaps and collisions.

## Revised host results

The revised build contains 169 source files, 880 framework classes and 168 server classes. All 750 stock JVM classes within the compiled top-level scope remain present. The tool reported 19,530 members on 717 owners and matched all 939 scoped stock annotations. For those JVM owners the audit found no missing nonblocked members, unexplained missing blocked members or direct static-list conflicts. A further 596 stock DEX members belong to external synthetic classes absent from JVM inputs. These include 460 blocked and 136 nonblocked entries that must be checked at the DEX stage. All four Settings descriptors remain present.

The 322 old transaction IDs are unchanged. The check also requires the reviewed append order of the nine new methods, with one in IApplicationThread, seven in IPackageManager and one in IPackageInstallerSession.

## Limits

The extra coverage check follows each compiled top-level class into its nested classes and looks for missing stock siblings. It recognizes compiler-generated names by pattern. Only a product DEX build can confirm their actual generation. The static-list check covers direct matches and excludes new generated resource names. This test does not regenerate product flags, evaluate inherited access, verify Binder wire layouts or permissions, or establish runtime compatibility. Keep the port disabled pending those checks.
