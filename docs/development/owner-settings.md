# Owner privacy shortcuts in App info

**Optional source overlay for Android 16 LineageOS 23.2. Host tested only.** Stock App info has one Permissions line summarizing granted groups. The overlay keeps that line and adds up to two shortcuts below it. Tap a row to open the system PermissionController for that app and permission group. Opening the row makes no grant or policy change.

For Instagram, keep contact permissions denied and turn off contact uploading inside the app. Prefer sharing through a picker. If library access is needed, review **Photos and videos** in PermissionController and choose selected items when offered. Check [All files access and other exceptions](../../scripts/privacy/README.md) separately. The [network policy summary](../../modules/nubia-settings/README.md) stays independent.

## Reading the rows

| Row | What App info can establish |
| --- | --- |
| Contact read and write permissions | Reports the read, write or both grant bits. If neither is set it reports no grant. This does not cover other permissions in the Contacts group. |
| Photo and video permissions | Reports the selected media grant if that bit alone is set among the three visual read flags. It cannot count or identify selected items. |
| Image or video grant reported | Open the group to check access. Compatibility mode can present an apparent broad grant even for a restricted selection. This summary never claims full-library access. |
| No media read grant reported | None of those three bits was set. This says nothing about picker URIs, app-created files, special access or cached copies. |
| Missing row | The app may not request the relevant permissions, may be unsupported, or the snapshot may be unavailable. Use the original Permissions page. Absence never establishes denial. |

Only installed, non-system, non-instant apps in Owner with a standard, unshared app UID and target SDK 33 or higher are eligible. A photo row requires an image or video read request. A contact row requires a read or write contacts request. Malformed or unavailable permission arrays suppress both. Summaries refresh with the App info fragment, including on resume. The existing permission listener also requests a refresh for changes to the displayed UID when the fragment is resumed and its view exists. The stock summary still receives its usual callbacks. These flags do not establish effective AppOps or actual data access. No Contact Scopes, Storage Scopes or restrictions on a recipient's copies are implied.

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

The fragment calls the helper in `refreshUi()`. The helper reads only the selected package's runtime permission metadata and checks UID membership. It avoids the fragment's cached MATCH_ANY_USER snapshot and rechecks identity and eligibility on tap. The launch follows frozen Settings' `RecentLocationAccessPreferenceController` pattern, setting ACTION_MANAGE_APP_PERMISSION, the system PermissionController package, the displayed package, the current user and either CONTACTS or READ_MEDIA_VISUAL. It never falls back to an implicit handler. The protected system action is intended for existing Settings. No manifest, role, service or platform permission is added.

## Verification boundary

The host test checks the frozen PermissionController manifest, `ManagePermissionsActivity` routing and `PermissionMapping.kt`. It stages the overlay, rejects reapplication, checks row order, compiles both helpers against the pinned API 36 system SDK and AndroidX Preference AAR using a temporary R stub, and runs 28 eligibility and grant-summary cases plus nine callback cases. Staging after the existing Nubia and network patches also succeeded on the frozen checkout.

The combined Settings app compiled, linked resources and completed R8 in an isolated build using the frozen target's existing dependencies. The unsigned candidate passed comparison against the verified signed routing update. Both use package com.android.settings, shared Android system UID, version code 36 and version name 16. Their compiled manifests match after resolving numeric references to resource names. The VPN and Nubia layouts match. Only the two expected preference rows were added to App info. The resource table adds ten names. All 26,137 old class definitions remain, with five additions for the helpers and their nested classes.

R8 reported missing AppFunctionContext and AppFunctionSchemaDefinition. Both APKs reference the former externally. Neither lists the latter as a DEX type. The complete external DEX type sets match after stripping array dimensions. This comparison cannot establish that the optional AppFunctions path works, or detect arbitrary method-body changes.

### Repeat the comparison

Use your existing isolated Lineage build for the matching target and stage the merged Settings tree at packages/apps/Settings inside that build. Generate the normal Settings module's unsigned APK and run zipalign on a separate copy. Use the matching host tools. Verify the installed fallback's signature, identity and digest independently before relying on it for rollback.

```sh
p=scripts/privacy/owner-settings
python3 -B "$p/test_verify.py"
"$TOOLS/zipalign" 4 "$UNALIGNED" "$CANDIDATE"
python3 -IB "$p/verify_apk.py" "$PREVIOUS" "$CANDIDATE" --tools "$TOOLS"
```

The comparison targets this specific build, including DEX 039, three DEX files and aapt2 output format. It checks the ZIP and DEX inventories, selected linked layouts and manifest. It does not authenticate signatures or prove runtime behavior. Run it again after signing. Keep platform signing keys and signed artifacts private.

### Phone checks still needed

Use the [code-free fixtures and manual matrix](owner-trial.md) for denied, selected, mixed, revoked and absent requests. Verify Back navigation, in-place refresh, unchanged grants on inspection, Owner restrictions, missing handlers, policy restrictions and unchanged networking and Nubia controls. Avoid exposing real data during tests. The new Settings build has not been installed. The current routing APK is the fallback if the next update fails.
