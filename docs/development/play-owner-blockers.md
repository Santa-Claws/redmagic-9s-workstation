# Single Owner Play pilot on Android 16

**First target a cold launch in a disposable system image.** Keep the daily ROM unchanged. [GrapheneOS documents](https://grapheneos.org/usage#sandboxed-google-play) Core and Store together in one profile. Fresh installs need no legacy GSF. Sign-in is optional for many Core clients and required for Store downloads. Installer consent can therefore be tested separately.

## 1. Qualify the inputs

The [December 21 signed catalog replay](play-catalog-generation.md) selects Core 264032035 and Store 85354840 for system companion 1011. Both [split clusters were parsed](play-services-identity.md). Companion 1009 selects older packages with a different Core process layout. The catalog supplies neither system companion.

[Configuration 179](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/dfa825dc74281ff8d6db90731f8facb44b3238c9/gmscompat_config#L332-L339) supplies limits of 245099999 and 84459999. The [upstream Android 16 installer](https://github.com/GrapheneOS/platform_frameworks_base/blob/8209fe0ab30eaf097c380bb373bc6433b29c3556/services/core/java/com/android/server/pm/PackageInstallerSession.java#L4936-L4977) applies them by default to Store-origin version changes. Startup has no equivalent version test. Our [stricter release check](play-update-policy.md) rejects both pairs. Require a fresh authenticated catalog, complete signer-verified pair and matching permitted policy before deployment. Keep historical inputs offline.

## 2. Join startup before attempting login

The [framework startup gate](play-services-callers.md) stays closed. The [SDK reader trial](play-services-read-trial.md) used a private protocol. The [upstream companion build](play-services-bundle-app.md) retains privileged calls. Neither implements an ordinary production connection.

Next implement binding ownership around [BoundRead](../../scripts/play-merge/services-sdk/BoundRead.java) in the test framework. Verify same Owner, nonshared ordinary caller UID, signer, component and generation at both ends. Invalidate on death, replacement or holder change. Compare the decoded result before any flag use. Trace the remaining dependencies in [GmsCompatApp.connect](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/core/java/com/android/internal/gmscompat/GmsCompatApp.java#L59-L77) and [companion connect](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/blob/ec7666502af6011bc3ed0356fa34746bde8e230e/src/app/grapheneos/gmscompat/BinderGms2Gca.kt#L50-L91), including settings initialization, process lifetime and the full config response. Fail closed on unsupported operations. After both apps launch, verify the [actual authenticator binding](play-sdk-account-check.md) before any opt-in sign-in.

## 3. Keep Store installs blocked

Both [reviewed Store bases](play-installer-options.md) request privileged INSTALL_PACKAGES and omit ordinary REQUEST_INSTALL_PACKAGES. Google's rationale is unknown. Splits cannot add it. [Android requires the declaration and user trust](https://developer.android.com/reference/android/content/pm/PackageManager#canRequestPackageInstalls()). [GrapheneOS adds three requests during package parsing](https://github.com/GrapheneOS/platform_frameworks_base/blob/aac75494497cf4ab8b52615d167ccb4d847b9e14/services/core/java/com/android/server/pm/ext/PlayStoreHooks.java#L10-L22), separately from confirmation handling. That [package-wide change](play-request-declaration.md) reaches beyond prompting. Prefer a publisher-signed base declaring the ordinary request. Preserve Store session ownership, source approval, explicit confirmation and cancellation. An independent installer can deliver its own packages only.
