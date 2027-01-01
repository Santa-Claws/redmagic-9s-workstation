# Rebuilding one Android 16 framework with the 1011 transport

**Experimental. Keep Play disabled.** The [private build](../../scripts/play-merge/services-bundle/test.py) now compiles the revised callers and all their Android framework dependencies in the overlay together. The diagnostic companion, historical companion, prebuilt overlay classes and generated app resources stay off that final compile classpath. The [server](play-services-bundle-server.md) and [auxiliary callers](play-services-bundle-extra.md) consume this same output. The [app diagnostic](play-services-bundle-app.md) records nine Kotlin errors and an incompatible provider in the full companion. The [smaller build](play-services-minimal.md) removes three unused services. The [provider review](play-services-provider.md) shows why the Gservices redirect stays excluded. The [stock resolver replay](play-services-stock-resolver.md) preserves the observer error across the complete reduced build. Keep these host results separate from a daily phone.

## Offline replay

Prepare the [caller lab](play-services-callers.md) with the frozen source, original Soong output, `companion-lab/joint7`, pinned caches and 1011 contract sources. The standard directory layout keeps `sources/lineage-23.2/out` beside the lab. Run from the project root with private scratch outside the checkout.

```sh
umask 077
OUT="$(realpath "$LAB/../sources/lineage-23.2/out")"
mkdir -p -m 700 "$LAB/companion-lab/services-bundle"
python3 -IBu scripts/play-merge/services-bundle/test.py "$LAB" "$OUT"
```

The first line prints a private run name. Keep its `build/` for the [server replay](play-services-bundle-server.md). Use `--classes-only` to stop after class and transaction checks. The child process first reproduces known failures and corrected slices. Later failures in the combined build are fatal. Output can include copyrighted inputs. Do not upload the run directory.

## Why the earlier class checks were insufficient

* Reusing the historical generated platform stubs changed 12 of 322 Binder transaction IDs. This build appends new platform operations after the existing operations and regenerates all affected AIDL classes. The 1009 and 1011 **companion** contracts still differ. Never connect mismatched endpoints.
* A new notification lambda in Activity changed the numbering of generated callback classes. Two nonblocked method names disappeared after D8 despite a successful source compile. Keeping that lambda inside the compatibility bridge preserves the caller's conditional and the generated stock names.
* The Settings changes use stock provider lookups with the guarded cache calls and two key checks. The replay omits the donor's unrelated settings namespace and preferences.

## Verified output

Two independent builds matched the pinned source and class inventories. The original compiler path also reproduced the historical 880 framework and 168 server classes byte for byte. The full replay ran the [DEX audit](play-sdk-joint-dex.md) with separate 1011 pins.

| Check | Observed result |
| --- | --- |
| Java compilation | 115 platform and 12 generated Java inputs, 885 class files |
| Stock API surface in scope | 750 JVM classes and 939 annotations retained, all three SettingsProvider calls resolved |
| Transaction compatibility | 322 existing IDs retained across three platform stubs |
| Stock D8 control | Six framework streams and one location stream matched byte for byte |
| Synthetic members | 595 of 596 external entries retained, including all 136 nonblocked entries |
| Boot flags | 743,557 to 744,994 members, no changed flags for retained members |
| Descriptor resolution | 1,516 added member IDs, zero unresolved under this check, 48 boot inputs examined |

The replaced blocked constructor belongs to an ActivityManager synthetic lambda. Its signature now takes the enclosing ActivityManager. The reference scan found no surviving references to the old constructor. The [API review](play-services-bundle-api.md) traces 160 labelled additions to inherited methods and identifies five possible lifecycle entry points. A name and descriptor match does not prove access rights, semantics, class initialization, package visibility, service lifetimes, bootability or app compatibility. No configuration has been accepted for release. No framework image, signature, system privilege or Google installation comes from this test.
