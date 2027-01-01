# Joint framework DEX replay

Run from the repository root on Linux after the [joint class check](play-sdk-joint-hidden.md).
Use the frozen tree, corresponding stock Soong output directory, clean joint build
containing `tree`, `classes` and `server`, and an existing private mode 0700 scratch
directory outside the repository and inputs.

```sh
python3 -IBu scripts/play-merge/sdk-joint-dex/replay.py \
    "$FROZEN" "$STOCK_OUT" "$JOINT_BUILD" "$PRIVATE_SCRATCH"
```

The check requires trusted local build tools and inputs from this specific build.
It runs offline, limits each D8 VM to four processors and a 4 GiB heap, creates a
temporary working directory and discards intermediate files on normal exit.
It never invokes Soong, changes Android policy or creates an installable image.

## What the replay established

* The stock Android 16 D8 wrapper, options and ordered libraries reproduced all
  six framework DEX streams and the one location DEX stream byte for byte before
  comparing each module's candidate. This compares unencoded DEX contents.
* Of 880 freshly compiled classes, 855 belong in `framework-minus-apex` and
  25 in `framework-location.impl`. The replay replaces all 750 and 24 respective
  stock family members, including nested classes, and checks that every replaced
  class has a fresh counterpart. It adds 106 classes. Putting the whole set in
  the first JAR would duplicate `LocationManager`. Omitting the generated
  JarJar rules left 94 unresolved flag references in an earlier trial.
* The candidate uses each module's generated repackaging rules and the framework's
  additional relocation rules. Across 48 boot inputs, the check found no duplicate
  types or references to the removed member. All 1,370 newly seen field and method
  IDs resolved by descriptor on their owner or an ancestor. Constructors require
  the exact owner.
* With stock stubs, annotation inputs and static lists, the host hidden API tools
  produced 744,847 member rows compared with 743,557 stock. Every retained row
  kept its flags. Of 596 scoped external synthetic members, 595 remain, including
  all 136 outside the plain blocked group. The sole loss was the blocked no-argument
  constructor on `ActivityManager$$ExternalSyntheticLambda2`. Its new constructor
  captures an `ActivityManager` and stays blocked.
* Of 1,291 additions, 1,137 were plain blocked, three blocked with test API tags
  and 151 carried SDK tags. Matching inherited or overridden methods can carry
  SDK tags. New public API exposure needs separate stub and API surface review.
  The script checks a digest of the complete trial flag output.

## Remaining limits

This reconstructs two DEX inputs from the pinned joint JVM classes. Other boot
inputs remain stock. Extra source changes outside those classes and the server
code require separate checks. The implementation dependency on
`framework-minus-apex-headers` in `frameworks/base/api/Android.bp` still needs
a real separate-module compilation with regenerated headers. Stock annotations
are reused after the joint annotation comparison. A full build must regenerate
the headers, stubs, annotation lists and encoded hidden API policy.

The descriptor test compares new IDs in the two modules against their combined
stock set. It cannot detect a newly used pre-existing ID, validate access flags,
instruction dispatch, reflection, ART verification, object behavior, system
server linkage or on-device compatibility. A passing replay alone gives no
basis to enable Play or flash a phone.
