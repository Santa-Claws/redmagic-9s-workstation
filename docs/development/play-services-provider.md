# Gservices on Android 16

**Keep the redirected provider out of the Owner port.** The exact GrapheneOS 1011 implementation requires different authority handling. Its caller list also gives no direct role to Google Play services or the Play Store. The [reduced companion diagnostic](play-services-bundle-app.md) excludes this Java file and all component declarations. Keep this provider out of the SDK manifest too.

## Evidence

1. The [upstream manifest](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/AndroidManifest.xml#L77-L84) exports a direct-boot-aware provider at `app.grapheneos.gmscompat.gservices` under the normal READ_GSERVICES permission. [GservicesProvider.onCreate](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/GservicesProvider.java#L29-L64) supplies the different authority `com.google.android.gsf.gservices`.
2. Stock `frameworks/base/core/java/android/content/ContentProvider.java` attaches the manifest authority before creation (2680–2686). Its query transport validates the URI before checking read permission (255–257). [RedirectedContentProvider](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/app/RedirectedContentProvider.java#L91-L106) changes the incoming authority before calling the superclass. The stock validator at 2794 is private. Java rejects the upstream override at line 103. Independently, stock URI validation at 2830 rejects the rewritten authority. Removing an annotation would leave that mismatch. The upstream superclass also forwards MIME type requests to the resolver and can log query arguments. The diagnostic never invokes these paths.
3. The [provider's own caller check](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/GservicesProvider.java#L122-L158) permits system, self, a matching companion package name, or an assigned Pixel eUICC package ID with matching UID. A same-name synthetic package in another user passes that isolated method. Android transport and profile enforcement precede it in a real call. This result says nothing about actual cross-user access. The provider reads static system flags. Its role is separate from framework Gservices flag overrides.
4. The original 885-class joined `ContentResolver.registerContentObserver` at 2769–2785 suppresses a denied registration for the Google authority even with compatibility disabled. The denial still stands, but ordinary callers lose the error. Restore stock propagation independently of provider exclusion.

## Offline check

Use the [app diagnostic's pinned cache and framework build](play-services-bundle-app.md). From the project root run

```sh
lab="$HOME/redmagic-workstation/.build-local/owner-lab"
bundle="$lab/companion-lab/services-bundle/check.xi4ckxf4/build"
python3 -IB scripts/play-merge/services-provider/test.py "$lab" "$bundle"
```

For a downstream fix, append the candidate `ContentResolver.java` path. The test compares the four-argument observer method with the pinned stock method and never compiles arbitrary candidate code. The original joined file fails this optional check. The stock file passes.

The Android compile control must fail at exactly the superclass override. The host test then runs extracted startup, URI, caller and observer methods in plain Java. It checks ten URI outcomes, ten caller decisions and six failed observer registrations. Two stock local URIs pass and all five redirected inputs fail. The test expects the old joined observer discrepancy as evidence of the regression.

The host models the URI builder, package information, UID, logging and a rejecting observer service. The Owner fixture has no media redirection or special user flags. The private stock validator remains intact throughout. No provider is attached to Android, no query or file access runs through it and no account, contact or device data enters this test. This check cannot establish whether any specific Google binary will work without the provider.
