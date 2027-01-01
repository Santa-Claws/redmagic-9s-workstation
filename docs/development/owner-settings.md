# Owner privacy shortcuts in App info

The later [Compose update and phone trial](owner-spa.md) cover the active App info screen on LineageOS 23.2. The results below apply to this intermediate build.

**Optional source overlay for Android 16 LineageOS 23.2. Host tested only.** Stock App info has one Permissions line summarizing granted groups. The overlay keeps that line and adds up to two shortcuts plus a read-only All files access warning below it. Tap a permission shortcut to open the system PermissionController for that app and permission group. Opening the row makes no grant or policy change.

For Instagram, keep contact permissions denied and turn off contact uploading inside the app. Prefer sharing through a picker. If library access is needed, review **Photos and videos** in PermissionController and choose selected items when offered. Check [All files access and other exceptions](../../scripts/privacy/README.md) separately. The [network policy summary](../../modules/nubia-settings/README.md) stays independent.

## Reading the rows

| Row | What App info can establish |
| --- | --- |
| Contact read and write permissions | Reports the read, write or both grant bits. If neither is set it reports no grant. This does not cover other permissions in the Contacts group. |
| Photo and video permissions | Reports the selected media grant if that bit alone is set among the three visual read flags. It cannot count or identify selected items. |
| Image or video grant reported | Open the group to check access. Compatibility mode can present an apparent broad grant even for a restricted selection. This summary never claims full-library access. |
| Location tags in library photos and videos may be visible | The app may receive embedded location when it reads accessible library files. This warning appears alongside the grant summary. It says nothing about live device location. |
| No media read grant reported | None of those three bits was set. This says nothing about picker URIs, app-created files, special access or cached copies. |
| All files access allowed | Android reports a separate special access grant. Shared files can be accessible beyond the photo selection. Review **Apps → Special app access → All files access**. This row has no button or toggle. |
| All files access could not be verified | The check failed or returned an inconclusive mode. Review the same system page. Ordinary permission shortcuts stay available. |
| Missing row | The app may not request the relevant permissions, may be unsupported, or the snapshot may be unavailable. Use the original Permissions page. Absence never establishes denial. |

Only installed, non-system, non-instant apps in Owner with a standard, unshared app UID and target SDK 33 or higher are eligible. A photo row requires an image or video read request. A contact row requires a read or write contacts request. Malformed or unavailable permission arrays suppress all three rows. The special access check runs for an eligible snapshot even without a visual read request or an All files declaration. Summaries refresh with the App info fragment, including on resume. The existing permission listener also requests a refresh for changes to the displayed UID when the fragment is resumed and its view exists. The stock summary still receives its usual callbacks. AppOps-only changes may need a return to App info to refresh. These snapshots cannot establish actual data access. No Contact Scopes, Storage Scopes or restrictions on a recipient's copies are implied.

## Contact and account visibility

An app can request both contact permissions even when its sign-in flow only mentions finding friends. If it requested write access and that bit is still denied, the Contacts row warns that allowing the group may enable edits and deletions. A granted write bit is already reported in the summary. A read-only request never gets this warning. Nothing opens or changes a contact.

The [frozen PermissionController](https://github.com/LineageOS/android_packages_modules_Permission/tree/ee30155a8872cd022b5b7fb1983fdcf09e752723/PermissionController/src) maps read, write and accounts permissions to Contacts in PermissionMapping.kt. AppPermissionViewModel.kt and KotlinUtils.kt can grant eligible group members together. Policy and individual permission flags can affect the result. ContactsProvider declares separate read and write permissions, and its update and deletion paths can modify existing data. The summary separately checks the two contact permission bits after returning to App info.

When the app requests contact read access, even if currently denied, the summary also warns that reading contacts may reveal linked accounts. In the frozen framework, AccountManagerService checks READ_CONTACTS and whether an account type’s authenticator holds WRITE_CONTACTS. This can affect default account visibility even for a modern app without GET_ACCOUNTS. Explicit account visibility settings and other rules can change the result. The warning makes no account query and implies no access to passwords or tokens.

Twenty-two host cases exercise the staged summary and view, including request order, independent read and write states, accounts alone, both warnings together, revocation and invalid data on a reused view. These simulations cannot verify the device dialog or final grant. See the [fixture matrix](owner-trial.md) for the device check.

## Reviewing limited access

Tap the photo row to see Android’s current choice. If **Allow limited access** is already checked, look for the pencil next to it to review selected items. Switching modes can change permissions immediately. For an app with no library grant, prefer sharing an individual copy instead of opening up library access.

The hint requires an image or video request and a reported selected-media grant. It follows the target SDK and implicit-request checks in PermissionController’s AppPermissionViewModel. Target 33 requires an explicit selection permission. Target 34 or higher can also qualify with an implicit request. A broad grant can coexist with the selected bit, so the hint is conditional. The system decides which option is checked, and feature flags or policy may hide or disable controls. The Android 16 AppPermissionFragment attaches a separate edit action for the checked limited option. The overlay leaves all actions to PermissionController. No selection, picker URI or file is queried.

## Photo location warning

Choosing a subset of the library restricts which items the app can read. An accessible item may still contain GPS coordinates. If that matters, share a copy with the location removed. The warning adds text to the existing summary, using one format string so translations can place the original grant description appropriately. It opens no new screen and performs no additional service or file queries.

The warning requires an existing photo row with a reported read grant and one of two signals in the same package snapshot.

* Android reports a grant for `ACCESS_MEDIA_LOCATION`.
* The app requests `ACCESS_MEDIA_LOCATION` and Android marks `READ_MEDIA_VISUAL_USER_SELECTED` as both implicit and granted. This compatibility path can matter even if the location permission itself appears denied. An explicit selected-media grant alone does not trigger the warning.

The rule follows the frozen `packages/providers/MediaProvider/src/com/android/providers/media/util/PermissionUtils.java` methods `checkPermissionAccessMediaLocation` and `checkPermissionAccessMediaCompatGrant`. Real data delivery also depends on runtime checks, the URI and the file itself. Settings never performs those checks on the app's behalf. A hidden warning does not establish that metadata is absent or redacted.

The library grant is separate from an individual [Photo Picker URI](media-trial.md). The frozen `MediaProvider.java` open path at lines 2905–2917 forces location redaction for standard and transcoded picker segments. Other paths, including the picker GET_CONTENT segment, can depend on caller checks. This summary cannot establish what a particular shared copy contains.

## Special access check

[All files access](https://developer.android.com/training/data-storage/manage-all-files) covers broad shared storage access through MediaStore and direct paths. A selected-photo grant and this special access can coexist. The warning does not inspect any files, permission history or saved URI grants.

The overlay uses the API 36 `AppOpsManager.checkOpNoThrow` overload with `OPSTR_MANAGE_EXTERNAL_STORAGE`, the displayed UID and its validated package. The frozen Settings `AppStateManageExternalStorageBridge` uses the deprecated spelling of the same check. Both dispatch to the same implementation. The overlay avoids the bridge's additional operations history and cross-user package queries.

* `MODE_ALLOWED` shows the warning. For `MODE_DEFAULT` the corresponding static permission grant flag decides, as in Settings' `AppStateAppOpsBridge.PermissionState.isPermissible()`.
* `MODE_IGNORED` and default without the grant hide the warning. No state says the app is isolated.
* An absent service, a failed check, `MODE_ERRORED`, an unresolved foreground mode or an unrecognized result shows the inconclusive warning. This deliberately avoids treating an error as a verified denial. AppOps can evaluate foreground rules before returning a mode. This is a point-in-time check.

No extra AppOps listener, access note, special-access launch or write was added. The permission listener and resume path remain the refresh points. Package lookup and AppOps are separate reads and can race a package change.

## Integration

From the repository root, set `ANDROID` to the reviewed frozen checkout. The first command tests on the host. The next commands assemble the existing Nubia and network sources and generate a six-file overlay in a new temporary directory.

```sh
: "${ANDROID:?Set ANDROID to the checkout}"
python3 -IB scripts/privacy/owner-settings/test.py "$ANDROID"
work=$(mktemp -d)
python3 -IB modules/nubia-settings/stage.py \
  "$ANDROID/packages/apps/Settings" "$ANDROID/device/nubia/sm8650-common/parts" "$work/Settings"
python3 -IB scripts/privacy/owner-settings/stage.py "$work/Settings" "$work/owner"
```

Review `$work/owner` before merging it over the disposable Settings staging copy. The only replaced files are `res/xml/app_info_settings.xml` plus `AppInfoDashboardFragment.java` and `AppPermissionPreferenceController.java` under `src/com/android/settings/applications/appinfo/`. All three must match pinned hashes. The overlay adds two Java helpers and one values XML. It can also be generated against unmodified Settings. To omit the shortcuts, retain the original staging copy.

```sh
cp -R "$work/owner/." "$work/Settings/"
```

The fragment calls the helper in `refreshUi()`. The helper reads the selected package's permission metadata, checks UID membership and checks the single All files operation. It avoids the fragment's cached MATCH_ANY_USER snapshot and rechecks identity and eligibility on tap. The launch follows frozen Settings' `RecentLocationAccessPreferenceController` pattern, setting ACTION_MANAGE_APP_PERMISSION, the system PermissionController package, the displayed package, the current user and either CONTACTS or READ_MEDIA_VISUAL. It never falls back to an implicit handler. The protected system action is intended for existing Settings. No manifest, role, service or platform permission is added.

## Verification boundary

The host test checks the frozen PermissionController manifest, `ManagePermissionsActivity` routing and `PermissionMapping.kt`. It stages the overlay, rejects reapplication, checks row order, compiles both helpers against the pinned API 36 system SDK and AndroidX Preference AAR using a temporary R stub, and runs 28 eligibility and grant-summary cases plus nine callback cases.

Another 20 cases run the staged refresh, eligibility and warning code with simulated services and preferences. They compare allowed, ignored and default decisions to the frozen Settings permission method, exercise a UID/package check without a manifest request, simulate a package UID mismatch and a revocation, suppress ambiguous identities and verify that the warning cannot be selected. The fixture runs summary binding and omits the click handler. It does not test Binder, a real UID override, live PermissionController navigation or effective file access. Staging after the existing Nubia and network patches also succeeded on the frozen checkout.

Another 67 cases exercise the location summary and selection guidance on targets 33, 34 and 36. The host compiles the two pinned MediaProvider method bodies with simulated package and data delivery services. It compares their results with the staged summary under image, video, direct, implicit, explicit, mixed, missing and revoked grants. It also tests malformed input, clearing the warning on the same view and delivery denial despite a positive signal. The Android view and resource lookups are simulated. No real media is read.

The three-row Settings build before the Contacts warning compiled, linked resources and completed R8 in an isolated build using the frozen target's existing dependencies. The unsigned candidate passed comparison against the verified signed routing update. Both use package com.android.settings, shared Android system UID, version code 36 and version name 16. Their compiled manifests match after resolving numeric references to resource names. The VPN and Nubia layouts match. Only the three expected preference rows were added to App info. The resource table adds 14 names. All 26,137 old class definitions remain, with five additions for the helpers and their nested classes.

R8 reported missing AppFunctionContext and AppFunctionSchemaDefinition. Both APKs reference the former externally. Neither lists the latter as a DEX type. The complete external DEX type sets match after stripping array dimensions. This comparison cannot establish that the optional AppFunctions path works, or detect arbitrary method-body changes.

### Verify the current three-row candidate

Compare against the routing-only update. The current verifier expects three inserted preferences and 17 new string names. It keeps the prior class, manifest, routing and Nubia checks. The original location-warning build passed with 14 names. The build including the Contacts warning was checked together with the [optional Tailscale shortcut](tailscale-settings.md). On-device verification remains pending.

Use your existing isolated Lineage build for the matching target and stage the merged Settings tree at packages/apps/Settings inside that build. Generate the normal Settings module's unsigned APK and run zipalign on a separate copy. Use the matching host tools. Verify the installed fallback's signature, identity and digest independently before relying on it for rollback.

```sh
p=scripts/privacy/owner-settings
python3 -B "$p/test_verify.py"
"$TOOLS/zipalign" 4 "$UNALIGNED" "$CANDIDATE"
python3 -IB "$p/verify_apk.py" "$PREVIOUS" "$CANDIDATE" --tools "$TOOLS"
```

If the previous APK already contains the same three Owner rows and all other overlays, including the same network features, run the verifier with `--previous-owner` instead. This mode requires the prior 15 Owner string names, exactly the two new guidance names, unchanged normalized layouts and manifest, and identical DEX type, class and ZIP inventories. It rejects a simultaneous change to the network resource inventory. Use the matching full overlay verifier for a combined change. The guidance update passed host simulation, staging on the relevant frozen files with both network overlays, and standalone AAPT2 compilation of its values XML. This does not verify a newly signed app.

The comparison targets this specific build, including DEX 039, three DEX files and aapt2 output format. It checks the ZIP and DEX inventories, selected linked layouts and manifest. It does not authenticate signatures or prove runtime behavior. Run it again after signing. Keep platform signing keys and signed artifacts private.

### Phone checks still needed

Use the [code-free fixtures and manual matrix](owner-trial.md) for denied, selected, mixed, revoked and absent requests. Check text wrapping with large fonts and confirm the pencil appears only where supported. Verify Back navigation, in-place refresh, unchanged grants on inspection, Owner restrictions, missing handlers, policy restrictions and unchanged networking and Nubia controls. The existing fixtures omit media location. To check the warning, use a dedicated disposable package requesting media location with an image read permission and test explicit and implicit selected media separately. Use only synthetic media. For All files testing use an empty disposable Android environment and a dedicated test package. Compare App info before and after manual changes under Special app access, including reopening the page after revocation. Never grant broad file access to Instagram for this test. Avoid exposing real data during tests. The new Settings build has not been installed. The current routing APK is the fallback if the next update fails.

The [optional Tailscale shortcut](tailscale-settings.md) opens the client’s settings from App info. It leaves app membership and Android network rules unchanged.

## Guidance build

The combined Settings build finished 80 build steps. The aligned unsigned APK has SHA-256 `6749efc18439cfba0fd16ffb0ebf8c71c3b54ffef3f5edfc71ec861d0764cdea`. It passed the comparison against the previous coverage build with two new names and the installed routing build with 52 new names and five rows. Both kept the expected VPN and Nubia layouts. These checks cover build content only. The phone still runs the earlier signed routing update.
