# Where the v179 ceilings apply

**The historical pair passes the donor's startup branch and fails our release policy.** These are different decisions. The donor's version map labels its values as maximum supported versions. The reviewed startup path does not compare either app against them. An initializer call alone cannot establish that a version is supported or that login works.

| API 36 arm64, companion 1009 | Core | Store |
| --- | ---: | ---: |
| Historical candidate | 263234035 | 85312740 |
| Holder 179, version map row 1008 | 245099999 | 84459999 |
| Donor package ID assignment minimum | 210000000 | 0 |
| Ordinary main process reaches donor init sink | Yes | Yes |
| Exact SDK snapshot matches | Yes | Yes |
| SDK withinCaps | No | No |
| Disabled framework or SDK enables | No | No |

## Reproduce offline

Use the read-only [donor source inputs](../) containing `fw/core/java` and `server/PackageExtInit.java`, joint7 overlay tree, [upstream session sources](../../../docs/development/play-catalog-plan.md#which-source-could-deliver-the-pair), [historical English package cache](../../../docs/development/play-config.md) and [holder 179 cache](../../../docs/development/play-config-path.md). Supply a separate private 0700 scratch directory. Use trusted immutable inputs throughout.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-release-policy/run.py \
  "$FROZEN" "$STOCK_OUT" "$INPUTS" "$PREVIEW_TREE" "$UPSTREAM" "$CATALOG" "$CACHE" "$SCRATCH"
```

The recorded run verified all 19 APKs, the exact signed catalog and the holder APK and payload. It passed 84 baseline assertions, 96 recheck assertions over 48 session attempts and the existing 752 installer-origin checks. The timestamp is historical. No APK code, Android process, actual install session, update request or network access runs. Nothing here authorizes deployment.

## Which row applies

[1009](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/src/app/grapheneos/gmscompat/GmsCompatConfigParser.java#L79-L122) and [1011](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/GmsCompatConfigParser.java#L79-L122) have byte-identical parsers. The holder's version labels the result. The parser reads the running companion's own long version code, [parses numeric headers](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/GmsCompatConfigParser.java#L214-L215) and [overwrites both values](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/GmsCompatConfigParser.java#L297-L301) for every header at or below that code. **The last matching row in file order wins.**

Both [170](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/gmscompat_config#L297-L304) and [179](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/dfa825dc74281ff8d6db90731f8facb44b3238c9/gmscompat_config#L332-L339) specify 242199999 and 84459999 at row 1000, then 245099999 and 84459999 at row 1008. Both reviewed companions reach row 1008. With no matching row both [model fields](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/core/java/com/android/internal/gmscompat/GmsCompatConfig.java#L40-L41) remain zero. Separately the [Android 16 session field](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/core/java/android/content/pm/PackageInstaller.java#L3037) starts at Long.MAX_VALUE before the Store hook.

Run the [row test](../services-config-rows/test.py) with the [885-class build](../../../docs/development/play-services-bundle.md) directory containing classes and input-framework.jar, the two linked app source roots with manifests, the 1009 root configuration and the same catalog, holder cache and private scratch as above.

```sh
python3 -IB scripts/play-merge/services-config-rows/test.py "$FROZEN" "$BUNDLE_BUILD" \
  "$APP1009" "$APP1011" "$CATALOG" "$CACHE" "$SCRATCH"
```

The test pins both parser copies, compiles one unchanged copy and calls its release entry point with host package records and collections. It reads the verified 179 APK and packages the 170 source into a temporary ZIP. Sixteen cases cover both boundaries, both companions, no match, a 64-bit version and an intentionally unsorted synthetic map with distinct Store values. The synthetic inputs test parser behavior only. Android package resolution, service refresh and release approval remain outside this replay.

## What this distinguishes

* **Identity and activation.** [PackageExtInit](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/services/core/java/com/android/server/pm/ext/PackageExtInit.java#L68-L150) assigns the IDs using package name, minimum version and a recognized signing certificate. The host passes verified base APK certificate lineages from apksig into frozen Lineage SigningDetails. Core needs the past signers in this sample. Store also matches with only its current signer. The latter is a control, insufficient for our exact history check. [GmsCompat.maybeEnable](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java/android/app/compat/gms/GmsCompat.java#L110-L175) reaches the init sink for both ordinary app identities. Unknown IDs, non-application UIDs, privileged apps and the special companion process do not reach it. The two-argument lookup separately filters disabled apps. UID, process, package record, release build, client-library absence and init sink are host fixtures. The test stops before GmsHooks initialization.
* **Store session limits.** The complete donor [adjustSessionParams](https://github.com/GrapheneOS/platform_frameworks_base/blob/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java/com/android/internal/gmscompat/PlayStoreHooks.java#L81-L108) asks for a config refresh on Core and Store targets, then assigns the appropriate session field. The [companion](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6/src/app/grapheneos/gmscompat/BinderGms2Gca.kt#L389-L439) requests a holder update via its App Store and reparses the local config. Our test substitutes the Binder response. An exception aborts the hook. A different version replaces the local object even when older, while a conflicting same-version reply leaves the original object in place. Those are synthetic ordering controls. They establish no ability to downgrade a signed holder. A real port must validate freshness and conflicts at a trusted source.
* **Installer guards.** The separate [origin replay](../catalog-plan/origins.py) compares distinct pinned revisions. The [upstream installer comparison](../../../docs/development/play-process-generation.md#release-boundary) covers the Android 16 QPR2 client-supplied session limit and installed-version exception. Android 17 QPR2 requires installed-version equality by default in that branch, even below the old limits. The configured first-party source is outside this particular guard. Ordinary third-party distribution is blocked at this guard, regardless of consent. In the disabled preview both ordinary and Store requests are blocked. No app-provided session field can establish a trusted release decision.
* **Local denial.** [SdkIdentity](../sdk-identity/SdkIdentity.java.in) requires exact snapshot identity and the stricter caps together. Their version sets are disjoint. Even a matching pair would still meet an unconditional refusal and an inert framework entry. The host executes these predicates directly against frozen PackageInfo and SigningInfo, including boundary and long-version controls. It does not test actual caller authorization.

Keep the current gates closed. A future release needs independently reviewed evidence for a fresh, jointly signed-off Core, Store, holder and companion combination on this ROM, plus trusted distribution, runtime and account tests. Store installation of other apps also needs [ordinary source consent](../../../docs/development/play-installer-options.md). Changing only a ceiling would solve none of those requirements.

## Recheck after a Store refresh

[StoreLimits](StoreLimits.java) is an offline comparison for the **three session fields only**. The trusted worker takes immutable copies of the current and returned version, Core limit and Store limit after the remote call. It refuses missing data or any disagreement. On agreement it always calls the [installed holder reader](../sdk-delivery/Installed.java.in) through the [v179 snapshot](../sdk-foundation/dictionary.py), including for a repeat request. This rechecks the fixed APK and payload, signature, installed identity and selection stability and runs the adapted parser. The exact local dictionary supplies the result. A wire token, client-chosen context or pair of matching values alone cannot establish freshness.

The second replay inserts this comparison at the simulated response boundary before the unchanged donor session code checks versions. The unfiltered replay remains the control. Both session targets cover valid equality, older and newer releases, 64-bit version mismatch, changed ceilings, missing values, holder removal after success, a mid-read replacement and a changed APK. Rejection must abort the hook and discard the session. Its untouched default limit is unbounded. The new code compiles against API 36 before using host PackageManager fixtures and actual APK verification. The joint host directory must contain the supplied `overlay/tree` and its companion parser inputs.

This compares one pinned historical release. It cannot detect different fields of a remote full config, which must never be published on this evidence. [Transport tests](../sdk-transport-state/) cover representation and permission checks. The [catalog checkpoint](../catalog-checkpoint/) addresses signed catalog order and age separately. Neither authenticates mutable in-process state. The fixed release admits no transition, even to a higher version. A real updater needs separately approved release history and age policy. It must use trusted local values atomically at enforcement, account for concurrent writers and holder removal, and avoid any Binder call under a shared config lock. This harness runs sequentially and changes no live session, framework hook or installer authorization.
