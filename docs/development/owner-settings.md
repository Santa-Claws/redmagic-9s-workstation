# Owner privacy shortcuts in App info

**Optional source overlay for Android 16 LineageOS 23.2. Host tested only.** Stock App info has one Permissions line summarizing granted groups. The overlay keeps that line and adds up to two shortcuts plus a read-only All files access warning below it. Tap a permission shortcut to open the system PermissionController for that app and permission group. Opening the row makes no grant or policy change.

For Instagram, keep contact permissions denied and turn off contact uploading inside the app. Prefer sharing through a picker. If library access is needed, review **Photos and videos** in PermissionController and choose selected items when offered. Check [All files access and other exceptions](../../scripts/privacy/README.md) separately. The [network policy summary](../../modules/nubia-settings/README.md) stays independent.

## Reading the rows

| Row | What App info can establish |
| --- | --- |
| Contact read and write permissions | Reports the read, write or both grant bits. If neither is set it reports no grant. This does not cover other permissions in the Contacts group. |
| Photo and video permissions | Reports the selected media grant if that bit alone is set among the three visual read flags. It cannot count or identify selected items. |
| Image or video grant reported | Open the group to check access. Compatibility mode can present an apparent broad grant even for a restricted selection. This summary never claims full-library access. |
| No media read grant reported | None of those three bits was set. This says nothing about picker URIs, app-created files, special access or cached copies. |
| All files access allowed | Android reports a separate special access grant. Shared files can be accessible beyond the photo selection. Review **Apps → Special app access → All files access**. This row has no button or toggle. |
| All files access could not be verified | The check failed or returned an inconclusive mode. Review the same system page. Ordinary permission shortcuts stay available. |
| Missing row | The app may not request the relevant permissions, may be unsupported, or the snapshot may be unavailable. Use the original Permissions page. Absence never establishes denial. |

Only installed, non-system, non-instant apps in Owner with a standard, unshared app UID and target SDK 33 or higher are eligible. A photo row requires an image or video read request. A contact row requires a read or write contacts request. Malformed or unavailable permission arrays suppress all three rows. The special access check runs for an eligible snapshot even without a visual read request or an All files declaration. Summaries refresh with the App info fragment, including on resume. The existing permission listener also requests a refresh for changes to the displayed UID when the fragment is resumed and its view exists. The stock summary still receives its usual callbacks. AppOps-only changes may need a return to App info to refresh. These snapshots cannot establish actual data access. No Contact Scopes, Storage Scopes or restrictions on a recipient's copies are implied.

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

Another 20 cases run the staged refresh, eligibility and warning code with simulated services and preferences. They compare allowed, ignored and default decisions to the frozen Settings permission method, exercise a UID/package check without a manifest request, simulate a package UID mismatch and a revocation, suppress ambiguous identities and verify that the warning cannot be selected. The fixture substitutes the ordinary shortcut binding. It does not test Binder, a real UID override, live PermissionController navigation or effective file access. Staging after the existing Nubia and network patches also succeeded on the frozen checkout.

The combined three-row Settings app compiled, linked resources and completed R8 in an isolated build using the frozen target's existing dependencies. The unsigned candidate passed comparison against the verified signed routing update. Both use package com.android.settings, shared Android system UID, version code 36 and version name 16. Their compiled manifests match after resolving numeric references to resource names. The VPN and Nubia layouts match. Only the three expected preference rows were added to App info. The resource table adds 13 names. All 26,137 old class definitions remain, with five additions for the helpers and their nested classes.

R8 reported missing AppFunctionContext and AppFunctionSchemaDefinition. Both APKs reference the former externally. Neither lists the latter as a DEX type. The complete external DEX type sets match after stripping array dimensions. This comparison cannot establish that the optional AppFunctions path works, or detect arbitrary method-body changes.

### Verify the current three-row candidate

Compare against the routing-only update. The current verifier expects three inserted preferences and 13 new string names. It keeps the prior class, manifest, routing and Nubia checks. The unsigned three-row build passed these checks after alignment. The phone still needs a separate test.

Use your existing isolated Lineage build for the matching target and stage the merged Settings tree at packages/apps/Settings inside that build. Generate the normal Settings module's unsigned APK and run zipalign on a separate copy. Use the matching host tools. Verify the installed fallback's signature, identity and digest independently before relying on it for rollback.

```sh
p=scripts/privacy/owner-settings
python3 -B "$p/test_verify.py"
"$TOOLS/zipalign" 4 "$UNALIGNED" "$CANDIDATE"
python3 -IB "$p/verify_apk.py" "$PREVIOUS" "$CANDIDATE" --tools "$TOOLS"
```

The comparison targets this specific build, including DEX 039, three DEX files and aapt2 output format. It checks the ZIP and DEX inventories, selected linked layouts and manifest. It does not authenticate signatures or prove runtime behavior. Run it again after signing. Keep platform signing keys and signed artifacts private.

### Phone checks still needed

Use the [code-free fixtures and manual matrix](owner-trial.md) for denied, selected, mixed, revoked and absent requests. Verify Back navigation, in-place refresh, unchanged grants on inspection, Owner restrictions, missing handlers, policy restrictions and unchanged networking and Nubia controls. For All files testing use an empty disposable Android environment and a dedicated test package. Compare App info before and after manual changes under Special app access, including reopening the page after revocation. Never grant broad file access to Instagram for this test. Avoid exposing real data during tests. The new Settings build has not been installed. The current routing APK is the fallback if the next update fails.
