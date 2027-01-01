# Removing dormant services from the Android 16 experiment

**Host only. Play remains disabled.** The [component review](play-services-bundle-api.md) found three public service classes that survived disabled registration. A disabled factory alone leaves the classes on the boot class path. This [smaller variant](../../scripts/play-merge/services-minimal/test.py) removes the classes, their framework factory and the carrier test AIDL interface in a private staging directory. No device configuration, permission, installation or signing step is involved.

## Reproduce

Use the complete [1011 build](play-services-bundle.md) including its generated flags and the corresponding [server run](play-services-bundle-server.md). Keep the pinned joint7 preview and stock Soong output in the same lab layout. Set `RUN` and `SERVER_RUN` to the respective directory names.

```sh
umask 077
WORK="${LAB:?set LAB to the private lab}/companion-lab"
OUT="$(realpath "$LAB/../sources/lineage-23.2/out")"
mkdir -p -m 700 "$WORK/services-minimal"
python3 -IBu scripts/play-merge/services-minimal/test.py "$LAB" "$OUT" \
  "$WORK/services-bundle/${RUN:?set framework run}/build" \
  "$WORK/services-bundle-server/${SERVER_RUN:?set server run}"
```

The first line names the new private run under `services-minimal`. Allow roughly 500 MiB scratch. Do not publish the outputs. The compiler helper is copied with just its three expected source counts changed. Framework javac still emits warnings including missing Kotlin annotation metadata. The server compile uses the baseline's extended classpath and treats warnings as errors.

## Results

* Removing `TestCarrierConfigService`, `ICarrierConfigsLoader`, `GmsCompatClientService` and `GmcMediaProjectionService` drops ten framework classes. Of 875 surviving classes, only GmsHooks and its nested RecentBinderPid differ in bytes. The factory method is absent. The server keeps 168 classes, with differences limited to GCarrierSettingsHooks, its parsing hooks and GmsCompatPkgParsingHooks.
* The carrier parser now returns null for extra services, matching PackageParsingHooks.java line 51. ParsingPackageUtils.java lines 2484–2490 already check for null before adding services. Disassembly checks null returns for both server service lists, the client helper and ActivityThreadHooks.instantiateService, and false for GmsCompat.canBeEnabledFor.
* The framework check covers 19,537 reported members, all 939 scoped annotations and 322 existing transaction IDs. The D8 controls reproduce seven stock DEX streams. The linkage scan checks 48 boot inputs and resolves all 1,440 added DEX member IDs (references and declarations) by descriptor. The check scans the selected sources, generated Java, framework and server classes and candidate DEX bytes for the retired service and factory names.
* Compared with the 885-class variant, exactly 70 boot member IDs disappear. Those include 53 blocked entries and 17 inherited methods bearing public API labels. No ID is added or relabelled relative to that variant. The same single blocked synthetic constructor replacement relative to stock remains.
* Of 1,368 additions over stock, 1,225 are blocked only. The remaining 143 match ancestor method labels on 64 owners absent from the API 36 public jar. Three of those methods carry both blocked and test labels. The only public direct component subclasses found among added owners are GmcBinderDefs.BinderDefStateListener and PlayStoreHooks.InternalBroadcastReceiver. Their constructor flags alone cannot establish runtime reachability.

## Integration limits

Keep stock MediaProjection. The earlier [auxiliary preview](play-services-bundle-extra.md) calls the removed projection service. The platform companion's TempServiceBinding also refers to the removed client. Both are pinned negative controls and excluded from this variant. The separate public SDK companion path already omits TempServiceBinding in `public-companion/adapt.py`. This test does not compile a companion or prove interoperability. Temporary client binding, projection support through this helper and carrier testing remain unavailable. The dormant server process prediction alone provides no projection support.

This is a framework DEX and server javac check. It cannot establish a full system build, boot, indirect component reachability, behavior on the phone, ordinary app compatibility or a safe activation path. The dormant package hooks still need independent review before any eligibility change.
