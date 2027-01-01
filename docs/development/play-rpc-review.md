# Companion Binder authorization matrix

Static review of the [pinned companion](https://github.com/GrapheneOS/platform_packages_apps_GmsCompat/tree/9ec311b87fb95a42a9c8b160b2c2a94ecbc58fb6) against the review5 framework. File and line references describe those inputs before generated edits. The last column gives proposed requirements. Runtime behavior remains unverified. See [integration gates](play-binder.md) and [config policy](play-config.md).

**Eligible** means the calling UID in this Android user resolves unambiguously to a current, enabled, eligible sandboxed package under the framework's verified identity policy. **Core** and **Store** additionally require the respective verified role. **Own** means the caller owns the supplied package under that same UID. Enforce these checks per transaction, before state changes, identity clearing or async dispatch. Process names, PID, request fields and prior handle acquisition cannot independently establish identity. Decide shared UID handling explicitly. Preserve ordinary client access where indicated.

## Provider entry points

The companion manifest declares one exported direct-boot-aware provider, RpcProvider. PersistentFgService and PendingActionReceiver are private. The donor's restricted branch accepts WRITE_GSERVICES or an eligible package. The staged provider removes that permission shortcut and checks calling package, UID and eligibility. Both branches return cached-capable Binder handles.

| Provider operation | Caller evidence | Recommended boundary |
| --- | --- | --- |
| call / RPC_GET_BINDER_IGms2Gca | GmsCompatApp.java 54–79 | Eligible and own. Fail closed on missing identity. |
| call / RPC_GET_BINDER_IClientOfGmsCore2Gca | GmsCompatApp.java 92–134 | Ordinary clients in this user. Keep separate from restricted dispatch. |
| Other call selectors | RpcProvider.kt | Reject unknown or malformed selectors without side effects. |
| query, getType, insert, delete, update | AbsContentProvider.java | Preserve inert null or zero responses. |

## IGms2Gca — 22 inbound methods

BinderGms2Gca.kt is the implementation. The donor records UID and PID on connect. BinderDefs verifies ownership on recognized lookups. The Android Auto crash permission condition applies to one reporting branch. Most methods otherwise rely on provider admission.

| Method | Framework or library caller | Required role and constraints |
| --- | --- | --- |
| connectGmsCore | GmsCompatApp.java 54–77 | Core. Check before proxy publication. Only the persistent process supplies the proxy. Handle null from other Core processes. |
| connect | GmsCompatApp.java 79 | Eligible, own. Reserve persistent Core and main Store roles. Core also reaches this method internally from connectGmsCore at BinderGms2Gca.kt 199. Prefer a private common registration helper. |
| maybeGetBinderDef | GmcBinderDefs.java 56 | Eligible, own. Keep BinderDefs.kt 107–132 checks. Treat process state as advisory. |
| onPlayStorePendingUserAction | PlayStoreHooks.java 174 | Store. Preserve installer consent and validate linkage to pending installation. The nullable package is a target. |
| maybeGetPlayStorePendingUserActionIntent | PlayStoreHooks.java 118 | Store. Check before consuming queued state. |
| showPlayStoreMissingObbPermissionNotification | PlayStoreHooks.java 388 | Store. Verify current need and deduplicate. |
| startActivityFromTheBackground | GmsHooks.java 464 | Eligible, own. Require an immutable activity PendingIntent created by the caller. Keep user-mediated notification flow. |
| showGmsCoreMissingPermissionForNearbyShareNotification | GmcActivityUtils.java 42, 101 | Core. Check permission state before prompting. |
| showGmsCoreMissingNearbyDevicesPermissionGeneric | GmsModuleHooks.java 51–64 | Core. Preserve Bluetooth permission prompt semantics. |
| showMissingPostNotifsPermissionNotification | NotificationManager.java 832 | Eligible, own. Verify before allocating a notification ID or suppression action. |
| maybeShowContactsSyncNotification | GmsCompatApp.java 54–77, 304 | Core. Preserve account and missing-permission conditions without reading contact data. |
| maybeShowGmsCoreRestrictedBackgroundDataNotif | GmsCompatApp.java 54–77, 319 | Core. Recheck restriction and throttle repeats. |
| onUncaughtException | GmsHooks.java 149–163 | Eligible, own report package. Validate type, application attribution and size before handling. Keep crash data private. |
| requestConfigUpdate | PlayStoreHooks.java 89 | Store for incoming RPC. Preserve the internal callback overload used by crash handling. Avoid trusting an unverified updater authority. |
| privSettingsGetString | Settings.java 3746, GmsModuleHooks.java 109 | Eligible. Restrict names to emulated keys and namespaces. |
| privSettingsPutString | Settings.java 3664, GmsModuleHooks.java 113 | Eligible. Validate key, namespace and value bounds before writing. Preserve nullable values. |
| privSettingsPutStrings | GmsModuleHooks.java 117, GmsCompatApp.java 188–199 | Eligible. Require a DeviceConfig namespace, equal array lengths and bounded entries. Validate the entire batch first. |
| privSettingsRegisterObserver | GmsCompatApp.java 207–245 | Eligible. Allow emulated unknown global or secure keys. Bind registration to UID and observer lifetime. |
| privSettingsUnregisterObserver | GmsCompatApp.java 257–269 | Eligible. Remove only the registering UID's observer. Preserve death cleanup. |
| getMediaProjectionNotification | GmsHooks.java 596–597, GmcMediaProjectionService.java 56 | Core. Return the fixed indicator only. Keep projection consent independent. |
| raisePackageToForeground | ContextImpl.java 2186, PowerExemptionManager.java 633, GmsHooks.java 537, GmcActivityManager.java 39 | Eligible. Preserve self retries. Require a reviewed basis for cross-package delivery such as Core messaging. Bound duration, target and frequency before binding. |
| maybeShowRcsRequirementsNotification | Binder.java 770–772, 1500, GmsHooks.java 680–718 | Core. Bugle is the upstream requester checked in Core. Treat the verification boolean as display context only. |

PrivSettings.kt uses device-protected companion preferences keyed by namespace. Reserve dedicated storage for emulation. Preserve intentional sharing only for documented keys. Review5 uses global, secure and config-prefixed DeviceConfig namespaces (GmsCompatApp.java 164–170). Avoid mapping arbitrary names to preference files.

## IClientOfGmsCore2Gca — five inbound methods

BinderClientOfGmsCore2Gca.kt implements the ordinary client surface. Applying Core eligibility here would exclude intended callers.

| Method | Caller | Existing behavior and recommendation |
| --- | --- | --- |
| maybeGetBinderDef | GmcBinderDefs.java 59 | BinderDefs verifies recognized owners. Preserve null on unknown interfaces and validate before callbacks. |
| getGmsCoreFileProxyService | GmsCoreFileServerClientHooks.java 149 | Getter assumes a live proxy. Handle absent, replaced and dead proxies without returning a stale handle. Coordinate any nullable contract change with callers. |
| showMissingAppNotification | Activity.java 6090 | Keep the existing speech services target restriction. Verify absence and rate-limit per caller. |
| showPlayIntegrityNotification | PlayIntegrityServiceWrapper.java 55 | Keep the UID check at line 42. Derive authoritative state from policy before presenting a suppression action. |
| onGoogleIdCredentialOptionInit | CredentialOption.java 303 | Keep Core availability and credential provider checks. Deduplicate prompts and preserve explicit user choice. |

## Related Binder directions and local adapters

| Method | Direction and evidence | Boundary |
| --- | --- | --- |
| IGca2Gms.updateConfig | BinderGms2Gca.kt 159 → BinderGca2Gms.java | Authenticate companion UID and verified system identity before accepting policy. Validate supported config versions. |
| IGca2Gms.invalidateConfigCaches | BinderGms2Gca.kt 169 → BinderGca2Gms.java | Authenticate companion and retain persistent Core check. |
| IGca2Gms.startActivityIfVisible | BinderGms2Gca.kt 209 → BinderGca2Gms.java | Authenticate companion and require visible Store UI and expected consent flow. |
| IFileProxyService.openFile | Core FileProxyService.java via ordinary client handle | Preserve canonical Core roots, searchable directories, public readable regular files and read-only descriptors. Review changes under locked boot. |

GmcBinderDefs.java 24–38 loads the selected Binder implementation in the **client process**. GLocationService.kt 324–343 selects the following local transactions. Client.kt uses the host app's own location permissions. Keep the adapter process-local and preserve OS permission checks, attribution, approximate accuracy and revocation. These methods are separate from the companion provider's remote interfaces.

| Local methods | Behavior to preserve |
| --- | --- |
| getLastLocation, getLastLocation2, getLastLocation3, getLastLocation4, getLastLocation5 | Use client identity and respect requested freshness and granularity where supported. |
| getCurrentLocation, getCurrentLocation2, ICancelToken.cancel | Bind cancellation to the originating request and stop delivery after cancellation. |
| getLocationAvailability, getLocationAvailability2 | Preserve permission-aware availability and callback identity. |
| registerLocationReceiver, unregisterLocationReceiver, updateLocationRequest | Maintain listener ownership, permission checks, cleanup and receiver attribution. |
| flushLocations | Scope delivery to registered listeners. |
| checkLocationSettings, isGoogleLocationAccuracyEnabled | Keep settings resolution user-mediated. |
| Classic and standard requestIntegrityToken | Local library wrappers in lib/playintegrity consult app policy. Preserve caller identity and user blocking choices. |

For one-way transactions evaluate side effects after dispatch. A successful send alone establishes no authorization result. Test legitimate caller paths and rejected roles on isolated fixtures before product integration.
