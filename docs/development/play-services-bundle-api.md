# Android 36 app visibility of the disabled 1011 framework

Run the [offline comparison](../../scripts/play-merge/services-bundle-api/test.py) with the frozen Lineage checkout, its stock Soong output and the completed 885-class services-bundle build directory.

```sh
python3 -IB scripts/play-merge/services-bundle-api/test.py "$FROZEN" "$OUT" "$BUILD"
```

Both clean builds gave identical results. All retained member flags matched stock. One blocked synthetic ActivityManager lambda constructor disappeared. The 1,438 new IDs break down as follows.

| Flags on additions | Count |
| --- | ---: |
| Blocked only | 1,278 |
| Blocked and test | 3 |
| SDK, system and test | 10 |
| Public, SDK, system and test | 120 |
| Core platform, public, SDK, system and test | 27 |

All 160 additions with API labels are methods. Every one matches the name, parameter types and return type of a stock ancestor method carrying at least the same API labels. The check follows the changed DEX superclass and interface hierarchy. It compares API labels separately from enforcement. For example, GmcUserManager.hasBaseUserRestriction has a blocked test label while its stock ancestor has an unsupported test label. No new field or constructor escapes the blocked category.

Of the 72 declaring types with API labels, 51 have the DEX public access bit. None of the 72 appear in the pinned Android 36 public android.jar. An inherited callback label alone gives no evidence that a caller can obtain an instance. This result covers the stock SDK and replayed hidden API inventory. It cannot predict regenerated Metalava stubs, runtime class loading or complete object reachability.

## SDK paths worth reviewing

* **Existing app metadata already takes a changed path.** In the candidate, ApplicationInfo.java lines 2157–2163 and 2269–2272 write and read AppInfoExt before taskAffinity. The default case still writes a marker. Ordinary parcel operations reach this code independently of the compatibility switch. Review same-build parcel round trips, including default and non-default metadata. Keep both ends on matching framework code. The hidden helper itself gains no SDK getter.
* **Manager selection stays stock on the reviewed normal path.** ContextImpl.java lines 470–475 and SystemServiceRegistry.java lines 958–964 check compatibility before selecting package and user wrappers. The location wrapper has an independent flag path at SystemServiceRegistry.java lines 673–675. In the matching server, PackageManagerHooks.getExtraAppBindArgs returns a zero-filled array after caller and install checks. ActivityThreadHooks.java lines 51–55 consumes the array. Preserve those zeroes even if other bind arguments change.
* **Five public component classes remain.** The three services are TestCarrierConfigService, GmsCompatClientService and GmcMediaProjectionService. The receivers are GmcBinderDefs.BinderDefStateListener and PlayStoreHooks.InternalBroadcastReceiver. Their no-argument constructors are marked blocked. The reviewed GmsCompat.canBeEnabledFor returns false, the server's maybeCreateClientService returns null and ActivityThreadHooks.instantiateService returns null. However, ActivityThread.java lines 5544–5551 then falls back to the app component factory. The public factory API in stock core/api/current.txt lines 5175–5183 uses class loading in AppComponentFactory.java lines 109–112 and 128–131. Thus the disabled special factory alone cannot establish that component lifecycle callbacks are unreachable. This static review did not test instantiation, demonstrate registration or identify a privileged caller.

Remove the testing-only carrier helper first. Its onCreate immediately requests two service bindings and its result handling waits on futures. Remove the matching dormant server declaration and framework consumers together. Omit unused client and projection services and keep dynamic receiver implementations private where practical. Retain existing OS enforcement and ordinary app identity throughout.

## Rechecking a smaller build

The importable `inspect(frozen, stock, build, flags_pin, dex_pin)` takes three Path objects and two independently reviewed SHA-256 strings. It returns public direct component subclass descriptors and a Counter of added flag combinations. Callers should enforce their own expected set and counts. The DEX pin hashes the C-locale ordered sha256sum listing of `changed-framework*/*.dex` relative to the build directory. The flags pin covers `flags` itself. The default command remains tied to the original candidate. Isolated negative controls rejected a changed retained label, duplicate ID and extra removal.

The component check covers direct subclasses of the five common Android component bases among owners of added IDs. It does not examine arbitrary class-loader behavior or indirect subclasses. No device, app execution, permission change or network is involved.
