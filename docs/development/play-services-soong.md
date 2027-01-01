# Stock Android 16 build boundaries for the disabled preview

The [stock resolver profile](play-services-stock-resolver.md) fits in three existing installable modules. No additional boot jar, package allowlist entry, companion APK, role, product package, permission or API signature file is needed for the header test. The eligibility gate stays disabled.

## Source placement

The private `delta/` contains 158 files relative to the Android root. It excludes the byte-identical stock ContentResolver and the donor's unused `GosPackageStateFlags` filegroup. All references below are relative to `frameworks/base` in the frozen tree.

| Delta | Existing path through Soong |
| --- | --- |
| 109 core Java and 10 AIDL | `core/java/Android.bp` lines 18–40 and `Android.bp` lines 63–68, 273–294, 490–539 include them via framework-core-sources. The framework-minus-apex-headers module breaks the location dependency cycle. The installable module is framework-minus-apex with stem framework. The framework module at lines 562–580 is a compile dependency. |
| 2 location Java | `location/Android.bp` lines 11–26 admits android.location. The framework-location implementation sees the relocated framework headers via `api/Android.bp` lines 489–510. |
| 37 services Java | `services/core/Android.bp` lines 11–28, 112–131 and 279–300 route four activity manager files through ProtoLog and the remaining 33 through the normal glob. services.core.unboosted feeds priority boosting and services.core, included by services at `services/Android.bp` lines 327 and 403. |

The check reads the stock product's boot and system server jar lists and pins these build definitions. No source is copied to the Android checkout.

## Offline replay

Use the same private lab, stock output and completed stock resolver run. The latter must retain its tree, src and gen directories. Keep generated intermediates private.

```sh
umask 077
WORK="${LAB:?set LAB to the private lab}/companion-lab"
mkdir -p -m 700 "$WORK/services-soong"
python3 -IBu scripts/play-merge/services-soong/test.py "$LAB" \
    "$(realpath "$LAB/../sources/lineage-23.2/out")" \
    "$WORK/services-stock-resolver/${RESOLVER_RUN:?set the run directory name}"
```

Each invocation retains a new run directory of about 124 MiB. Use only trusted frozen sources and matching stock intermediates. The script checks pinned argument lists from the stock Ninja fragment and invokes selected tools directly. It never executes a Ninja command string.

* All ten AIDL files passed with the stock include order, tracing and transaction names. Six produced Java interfaces, three of them new. Their bodies matched the previous host generator after excluding the invocation comment. The other files declare parcelables. Stock already lists framework-core-sources in its permission enforcement exceptions. Compilation provides no assurance of caller authorization.
* Stock Turbine output, core merge, relocation and the location header reproduced the pinned stock bytes. The core replay used 6,602 Java sources, 480 source jars and 149 classpath entries. The delta added 54 Java sources plus three generated interfaces. Across 21,451 stock core headers there were 91 additions, 43 changes and no removals. The same delta survived relocation over 24,916 stock headers.
* The location implementation went from 81 to 82 source files, with one class added and all 332 existing headers unchanged. The test checks the new class bytes separately because the transitive metadata records the private header path. A deliberate attempt with stale stock core headers failed at HookedLocationManager.java lines 7 and 23 resolving GosPackageState.

## Integration limits

These checks cover header compilation. They reuse unchanged stock source jars and substitute generated interfaces directly, so regenerated source sharding and the complete dependency graph still require confirmation. The replay does not test Metalava, annotation processing, full method bodies, ProtoLog, lock boosting, final hidden API flags, dexpreopt, image packaging, service registration or runtime behavior.

The public, system, module-lib and test location Metalava manifests omit the implementation-only framework headers. The hidden location subclass mentions GosPackageState in a signature. Before a larger build, either validate all four stub surfaces with the actual overlay or remove this dormant dependency. In the reviewed server, `com/android/server/ext/PackageManagerHooks.java` lines 70–74 returns an unpopulated flags array. A smaller derivative could preserve the reserved array slot, drop the location flag setter in ActivityThreadHooks, restore the stock location factory in SystemServiceRegistry and leave both location sources stock. That derivative would need its own compilation and DEX checks.

The [stock location profile](play-services-no-location.md) eliminates the cross-module dependency and reproduces all 332 location headers with the candidate core.
