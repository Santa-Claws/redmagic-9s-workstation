# Owner permission shortcuts in Android 16 App info

On this LineageOS build, long-press an app and open **App info**. The active screen is Settings’ Compose `SpaActivity`. The original [fragment implementation](owner-settings.md) alone missed that route. Relevant third-party apps now show shortcuts below Android’s existing Permissions row. Select a shortcut to review the Android permission group. Android’s PermissionController makes any grant decision.

| Row | What it tells you |
| --- | --- |
| Contact read and write permissions | The reported read and write grants. Apps that request write access can edit or delete contacts when allowed. A read grant can reveal accounts associated with contacts. |
| Photo and video permissions | The reported media grants, including limited selection. A selection grant can exist with [zero selected photos](owner-avd.md). |
| All files access | An additional warning if broad file access is allowed or the check is uncertain. |
| Storage & cache | Instagram gets a reminder about [previously shared items](owner-summary.md). Its usual destination stays in place. |

These shortcuts cannot filter individual contacts, intercept storage reads or recall copies already held by an app. They leave Android’s existing permissions and networking choices untouched. Review actual access in Android’s permission manager. A missing shortcut can mean the app did not request the group or that the check failed.

## Device trial on LineageOS 23.2

We verified a local rollback APK against the installed update before applying the signed Settings update. The platform certificate, aligned payload and installed APK digest passed independent checks. Android kept its existing data and SELinux stayed enforcing. No new root grant, OS image or reboot was required.

| Code-free test app | Rows seen | Verified destination after a tap |
| --- | --- | --- |
| Contacts read | Contacts and the read warning | Contacts and accounts for the read app |
| Contacts write | Contacts and the edit warning | Contacts and accounts for the write app |
| Read, write, photos, videos and selected media | Both shortcuts and both contact warnings | Contacts and accounts, then Photos and videos for the same app |
| Route Check, separate control with executable code | Neither shortcut | App info still showed network and storage controls |

Each of the four navigation tests returned to the expected App info screen. The [three empty packages](owner-trial.md) had all seven requested runtime grants denied before and after testing and were removed. No real contact or media picker was opened. Instagram was absent. Its extra hint, live grant changes in the new UI, other locales and other devices remain untested.

## Build and compare

Run the stage on the frozen Settings sources. Layer its output **above** the [Owner summary](owner-summary.md) overlay and all of that build’s prerequisites. Keep the build directory private and separate. Stage writes a few files, so it needs the complete underlying tree to build.

```sh
settings="$ANDROID/packages/apps/Settings"
python3 -IB scripts/privacy/owner-spa/test.py "$settings"
mkdir -p "$SCRATCH/extra/packages/apps"
python3 -IB scripts/privacy/owner-spa/stage.py "$settings" "$SCRATCH/extra/packages/apps/Settings"
```

Rebuild the same platform Settings target and align the output before comparing it with the unsigned summary build.

```sh
python3 -IB scripts/privacy/owner-spa/verify_apk.py "$SUMMARY" "$SPA" \
  --tools "$OUT/host/linux-x86/bin" --dexdump "$ANDROID/prebuilts/sdk/tools/linux/bin/dexdump"
```

The run passed five paired render cases and 68 navigation and recheck cases. Both screens use the same Java snapshot, formatter and explicit launch validation. The Compose observer refreshes while resumed. Unsupported apps and failed snapshots fall back to the normal Android controls.

The aligned test build SHA-256 was `4c64bbbcfad006b6d108ba29b56d43b38cab5bc3295a1cbba743092c8a2b67d7`. Compared with the [reviewed summary build](owner-update.md), the manifest, resources, assets and all other non-DEX payloads matched. The compiled comparison found 18 added classes, 87 added methods, 14 removed methods and 16 changed methods. Check the installed platform signer separately. Keep the original verified update locally for rollback. This project distributes source and checks only.
