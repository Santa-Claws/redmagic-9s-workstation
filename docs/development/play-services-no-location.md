# Disabled Android 16 preview with stock location

This private host replay removes the dormant location hook from the [stock resolver profile](play-services-stock-resolver.md). Location services remain part of Android. The preview stays disabled and no phone, account, permission or location setting changes.

## Why remove the hook?

In the [previous header replay](play-services-soong.md), the new location subclass failed to resolve GosPackageState against the stock core. It brought a hidden dependency into a separately built module with its own Metalava inputs. The reviewed server's PackageManagerHooks.java lines 70–74 already returns a zero-filled flags array for these hooks.

The derivative leaves LocationManager and the rest of framework-location stock, restores the exact stock location factory in SystemServiceRegistry and removes the setter call in ActivityThreadHooks. It keeps AppBindArgs index 1 reserved so the layout stays stable. The resulting source delta fits inside framework-minus-apex and services. For source placement omit the donor core/java/Android.bp and the stock copy of ContentResolver.java retained in the javac fixture. The header check excludes both.

## Reproduce offline

Use trusted frozen inputs and a complete resolver run retaining its flags, tree, classes, src and server directories. Keep the generated run private.

```sh
umask 077
WORK="${LAB:?set LAB to the private lab}/companion-lab"
mkdir -p -m 700 "$WORK/services-no-location"
python3 -IBu scripts/play-merge/services-no-location/test.py "$LAB" \
    "$(realpath "$LAB/../sources/lineage-23.2/out")" \
    "$WORK/services-stock-resolver/${RESOLVER_RUN:?set the resolver run directory name}"
```

## Measured boundaries

* javac compiled 110 framework sources plus 11 generated Java files to 850 classes. The previous set lost exactly 25 location classes. All 162 changed class files belong to the two edited families. All 168 server classes matched their earlier hashes. Existing annotation and deprecation warnings remain.
* Stock AIDL flags produced the same six interface bodies. Turbine, the core merge and Jar Jar reproduced the earlier candidate headers. Replaying all 81 unmodified location sources with stock and candidate core headers produced identical bytes for all 332 location classes. The stock control also reproduced the whole header jar. This removes the observed stale-header failure. The check scans source, compiled classes, candidate headers and rebuilt core DEX for the removed subclass name.
* The member replay matched all 939 annotation entries and retained 322 transaction IDs across the three checked AIDL stubs. Stock D8 reproduced six core DEX streams before substitution. The boot replay replaces only framework.jar and keeps the stock framework-location jar. It checked 48 boot inputs for duplicate owners and stale member references. All 1,422 new DEX member IDs resolved by descriptor.
* The flags comparison found 1,351 additions over stock, down by 15 members on the removed subclass and one synthetic location listener member. Every retained ID keeps its flags. The previously observed blocked ActivityManager synthetic constructor replacement remains. Of the additions, 1,216 are blocked only and 135 have inherited API labels on owners absent from the SDK 36 public jar. Both previously reported public receiver subclasses retain blocked members.

Header and DEX checks do not exercise a complete Soong graph, Metalava, service transformations, ART access checks, process startup or runtime location behavior. They establish no Google app compatibility or installation authorization.
