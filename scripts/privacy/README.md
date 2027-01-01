# Instagram permission review in Owner

On Android 16, start with the [tested Compose App info update](../../docs/development/owner-spa.md). The [optional Owner App info overlay](../../docs/development/owner-settings.md) adds per-app shortcuts for contacts and visual media with a [code-free test matrix](../../docs/development/owner-trial.md). It uses the Android permission controls already on the phone. Review the [Settings update checks](../../docs/development/owner-update.md) before replacing a privileged app.

Long-press Instagram → App info → Permissions for the fastest phone-only review. The optional ADB helper reports selected runtime grants and can open the same [Android Settings screen](https://developer.android.com/reference/android/provider/Settings#ACTION_APPLICATION_DETAILS_SETTINGS). It never launches Instagram, requests root, changes permissions or installs a service.

From the repository root, select the RedMagic transport from `adb devices -l` and substitute its numeric ID for `ID`. Keep the device list private. Transport IDs change on reconnect.

```sh
adb -t ID shell -T sh -s < scripts/privacy/instagram-review.sh
```

If **App info → Wi-Fi & mobile data → Allow network access** is off, the helper previews the saved Wi-Fi, mobile data and VPN switches without unblocking Instagram. Wi-Fi or mobile data could allow direct traffic. With only VPN enabled, Lineage requests a VPN but cannot guarantee coverage. With all three off, Ethernet could still allow direct traffic. Keep access off if even a brief direct connection is unacceptable.

To open App info after the audit, unlock the screen and use the explicit launch command.

```sh
adb -t ID shell -T sh -s open < scripts/privacy/instagram-review.sh
```

The helper expects NX769J, LineageOS 23.2 for tiro, enforcing SELinux, active Owner and the exact package com.instagram.android. An absent package produces a short status and no launch. The checks select a device family and build, without authenticating the hardware or app signer. Only run on the intended device. The parser uses [Lineage's package dump format](https://github.com/LineageOS/android_frameworks_base/blob/9267ac4a5fd7a2480466c486f956b5c1698b147d/services/core/java/com/android/server/pm/Settings.java) and keeps raw package data and access history on the phone. Unknown rows are omitted. Missing output never establishes denial. Check App info after updates or if parsing fails.

See the [Owner summary](../../docs/development/owner-summary.md), [access controls](../../docs/development/owner-access.md), and [permission callback checks](../../docs/development/owner-access-runtime.md) for the offline Settings candidate. The [routing guide](../../docs/development/app-routing.md) covers the separate VPN summary, Tailscale app list and limits of each route indicator.

## Review in Settings

1. Deny contacts and disable contact uploading inside Instagram. Leave location, nearby devices, phone and SMS denied. Revocation cannot recall existing copies.
2. Share a photo explicitly or use the system picker. If Instagram needs library access, choose [selected photos and videos](https://developer.android.com/about/versions/14/changes/partial-photo-video-access) where offered. On the reviewed Android 16 build, go to Permissions → Photos and videos. If **Allow limited access** is already checked, use the pencil beside it to review or edit the selection when offered. Switching to limited access can change the grant before the picker opens. Recheck the mode even if you cancel. Grant flags alone can be ambiguous in compatibility mode. Check Special app access → All files access separately. Previously shared URIs, app-created files and cached copies can remain available.
3. Use one-time camera and microphone access when offered or limit them to foreground use. Leave notifications available for DMs. Check Privacy dashboard for actual access and [routing controls](../../docs/development/app-routing.md) separately. This snapshot cannot verify effective AppOps, Magisk grants, service access or VPN behavior.
4. Verify with two synthetic photos and a dummy contact. Select only one photo. Check that the in-app gallery cannot enumerate the other photo or the contact. The system picker itself can show the complete library. Revoke the selection and repeat after reopening. Do not upload real data for testing.

## Reading All files access

Check **Settings → Apps → Special app access → All files access** even after choosing limited photos. The helper reports `allow` only for an explicit saved AppOps mode. A non-default UID mode takes priority over the package mode. If the UID says `deny` and the package says `allow`, the helper reports **unconfirmed**. It also reports **unconfirmed** for other non-allow modes, failed queries, duplicate rows or unfamiliar output. This does not establish denial. The helper keeps operation history on the phone.

In the reviewed LineageOS 23.2 source, `AppOpsService.java` prints UID overrides before package records for `cmd appops get`. Both `checkOperationUnchecked` and `getAppOpMode` prefer the override. Settings uses `setUidMode` in `ManageExternalStorageDetails.java`. The [Owner App info warning](../../docs/development/owner-settings.md) uses Android’s live check, which can also reflect restrictions and a static permission grant. Neither check lists files or verifies what Instagram can read.

## Remaining scope port work

The [frozen PermissionController](https://github.com/LineageOS/android_packages_modules_Permission/blob/ee30155a8872cd022b5b7fb1983fdcf09e752723/PermissionController/src/com/android/permissioncontroller/permission/ui/model/grantPermissions/StorageGrantBehavior.kt) already supports media selection. Android [contact pickers](https://developer.android.com/guide/components/intents-common#Contacts) can share a specific result when an app supports that flow. Start with denial for Instagram. [Graphene scopes](https://grapheneos.org/features/#storage-scopes) are useful if an app requires broader permission checks while access must stay limited.

The following paths were inspected at GrapheneOS release 2026042100 as historical references. Reconcile with the chosen ROM revisions and security updates before porting.

* Shared state — trace [GosPackageState](https://github.com/GrapheneOS/platform_frameworks_base/blob/2026042100/core/java/android/content/pm/GosPackageState.java), GosPackageStateFlag and DerivedPackageFlag into package-manager persistence, authorized editors, runtime cache invalidation and package uninstall. Coordinate this work with GmsCompat.
* Contact Scopes — combine [ContactScopes](https://github.com/GrapheneOS/platform_frameworks_base/blob/2026042100/core/java/com/android/internal/app/ContactScopes.java) authority and observer handling with [ScopedContactsProvider](https://github.com/GrapheneOS/platform_packages_providers_ContactsProvider/blob/2026042100/src/com/android/providers/contacts/ScopedContactsProvider.java), ContactScopesUiHelper and [PermissionController cscopes](https://github.com/GrapheneOS/platform_packages_modules_Permission/tree/2026042100/PermissionController/src/com/android/permissioncontroller/cscopes). Test empty results, selected numbers and groups, direct provider access, notifications, writes and revocation.
* Storage Scopes — combine [StorageScopesAppHooks](https://github.com/GrapheneOS/platform_frameworks_base/blob/2026042100/core/java/com/android/internal/app/StorageScopesAppHooks.java) with [StorageScopesHooks](https://github.com/GrapheneOS/platform_packages_providers_MediaProvider/blob/2026042100/src/com/android/providers/media/StorageScopesHooks.java), MediaProvider identity and FUSE checks, and [PermissionController sscopes](https://github.com/GrapheneOS/platform_packages_modules_Permission/tree/2026042100/PermissionController/src/com/android/permissioncontroller/sscopes). Test queries, direct reads and writes, directory traversal boundaries, metadata access, persisted grants and revocation.

Implement provider enforcement before any compatibility UI. Neither scope port is active in this helper.

## Network review after reinstall

Run the same helper again after a full reinstall and before launching Instagram. It compares the current Owner package path, version, UID and exclusive ownership twice, with a third comparison before the optional App info launch. These identifiers stay on the phone. A new install can receive a different UID. The helper keeps no prior number and never reapplies an old rule.

The helper reads the Lineage data policy twice, around the permission checks. Incomplete dumps, unsupported values and mismatched observations suppress the preview. Turning off VPN data does not select a direct route. Check the VPN client’s app list, exit node and actual route coverage separately. Read the [policy ownership tests](../../docs/development/network-reuse.md) and [routing limitations](../../docs/development/app-routing.md).

These are separate snapshots. They can miss a change and reversal between reads. The helper cannot prove the package publisher, whether current connections are blocked, or whether a VPN covers public addresses. If the phone reports an unknown state, check the system pages. Installed applications outside the ordinary data app directory and shared UIDs are unsupported.

## Offline tests

`python3 scripts/privacy/test_instagram.py` runs simulated shell responses without ADB. Tests cover Owner filtering, redaction, launch gating, device checks, malformed data, missing packages, identity changes, 30 UID and package AppOps combinations, operation history and 48 network policies including all eight saved switch combinations while blocked. The section parser must match the routing trial. On the RedMagic running LineageOS 23.2, the missing Instagram case passed. The network-only checks also read two stable snapshots of the project desktop app. Instagram remains untested while installed.

## Choosing a contact

Keep Instagram's Contacts permission denied. Apps that support selecting a phone number can use Android's picker. Read the [permission-free picker test and privacy limits](../../docs/development/owner-contact-picker.md) before sharing a row. The recipient may also receive metadata. Manual entry avoids that exposure.
