# Disabled framework with stock ContentResolver

The [minimal profile](play-services-minimal.md) silently returns when Android denies observer registration for `com.google.android.gsf.gservices`. A caller could believe it had registered and wait for changes it will never receive. The catch grants no access. In the pinned stock `frameworks/base/core/java/android/content/ContentResolver.java` lines 2726–2735, the four-argument overload translates only RemoteException. The minimal version at lines 2768–2786 also catches SecurityException outside the compatibility check.

This host variant replaces the whole file with the frozen Lineage version. It keeps the old minimal profile intact for comparison. Eligibility stays disabled. There is no provider, permission, manifest or system service change.

## Why restore the entire file

* The minimal profile calls the eligibility check for query results and failures (1250–1286), inserts (2221), provider-client failures (2608), and observer registration and removal (2770, 2797). Its unstable provider catch at 2573 calls `GmsCompat.catchOrRethrow` even when disabled. That helper at `android/app/compat/gms/GmsCompat.java` lines 236–242 rethrows the same exception when disabled. Review found no second unconditional suppression in this file.
* The public Java getter at 4018–4020 remains present even with eligibility off. Its boot flag is blocked, and it is hidden from the public SDK. The restored source removes that extra member and all resolver dependencies on the preview hooks. It cannot support the donor's private settings observers or query adjustments if those features are considered later.

## Offline replay

Use the private lab and a successful minimal run with its DEX and flags still present. Set `MINIMAL_RUN` to its directory name.

```sh
umask 077
WORK="${LAB:?set LAB to the private lab}/companion-lab"
OUT="$(realpath "$LAB/../sources/lineage-23.2/out")"
mkdir -p -m 700 "$WORK/services-stock-resolver"
python3 -IBu scripts/play-merge/services-stock-resolver/test.py "$LAB" "$OUT" \
  "$WORK/services-minimal/${MINIMAL_RUN:?set minimal run}"
```

The first output line gives the new private run name. Allow 500 MiB. Keep the artifacts private. The script pins both input trees, compiled class sets, changed DEX streams and flags. It reuses the minimal compiler and member checks with local expected output digests. The framework compiler still warns about missing Kotlin annotation metadata.

To repeat the independent observer denial replay, set `RUN` to the original 885-class bundle directory name and `RESTORED_RUN` to the new run name.

```sh
python3 -IB scripts/play-merge/services-provider/test.py "$LAB" \
  "$WORK/services-bundle/${RUN:?set framework run}/build" \
  "$WORK/services-stock-resolver/${RESTORED_RUN:?set restored run}/tree/frameworks/base/core/java/android/content/ContentResolver.java"
```

## Results and limits

Only ContentResolver and its nested classes differ in bytecode, ten of 875 classes. All 168 server classes match the minimal build. The comparison covers 19,536 JVM members, 939 scoped annotations and 322 stock Binder transaction IDs. D8 reproduced all seven stock control streams. The linkage check resolved all 1,439 new DEX member IDs by descriptor across 48 boot inputs. The same blocked synthetic constructor replacement relative to stock remains. Relative to minimal, the only boot member removed is the blocked `ContentResolver.getContext()` getter. Of 1,367 additions over stock, 1,224 are blocked only and 143 retain inherited labels on 64 owners absent from the SDK 36 public jar. The same two direct receiver subclasses remain.

The separate host fixture reproduced the swallowed denial in the original bundle and confirmed propagation with the stock file. It exercises the extracted method with a simulated service. These checks establish neither device behavior nor compatibility with any installed Play app. They do not build or install a ROM.

The [stock module replay](play-services-soong.md) checks source inclusion, AIDL generation, header compilation, relocation and the location dependency separately.
