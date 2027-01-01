# Review Instagram’s existing file access in Owner

1. Long-press Instagram → **App info → Permissions**. Check that Contacts and other unwanted permissions remain denied. Under **Photos and videos**, check the existing mode. The [permission review](../../scripts/privacy/README.md) covers limited access and the separate All files access setting.
2. Return to **App info → Storage & cache**. Scroll to the bottom. Look for provider names with counts above **Clear access**. These are persisted URI grants, which can survive denial of broad library access. A URI can refer to a file or an entire directory tree.
3. **Leave Clear access untouched during inspection.** Return with Back. The rows offer no individual selection. There is no need to clear cache or storage.

See the [grant lifetime replay](media-retention.md) before revoking anything. Force stop can leave a saved picker read in place. Bulk revocation can affect unrelated documents and cannot retrieve files the app has already copied.

The list can merge providers with identical labels and omit providers that no longer resolve. Temporary grants do not appear. An empty list cannot prove Instagram lacks access. The selected media list and these grants are separate checks. Neither accounts for copies Instagram has already saved or uploaded.

When allowed, **Clear access** immediately requests revocation across the target app’s incoming URI grants for this user, including temporary grants and Downloads. It has no confirmation dialog in the reviewed flow. It can interrupt ongoing file use. It cannot guarantee that already-open handles close, prevent future sharing, or revoke broad runtime permissions. An administrator or system policy can restrict this control.

## Frozen Lineage 23.2 evidence

* In `packages/apps/Settings/src/com/android/settings/applications/`, `appinfo/AppPermissionPreferenceController.java` passes the selected package to PermissionController using `ACTION_MANAGE_APP_PERMISSIONS`. Separately, `appinfo/AppStoragePreferenceController.java` leads to `AppStorageSettings.java`. Its click handler and `refreshGrantedUriPermissions()` control the URI section.
* In `frameworks/base/core/java/android/app/`, `ActivityManager.java` delegates to `UriGrantsManager.java` with the context user. In `frameworks/base/services/core/java/com/android/server/uri/UriGrantsManagerService.java`, compare `getGrantedUriPermissions()` with `clearGrantedUriPermissions()` and `removeUriPermissionsForPackageLocked()`. Only the list requires persisted modes.

From the project root, run with Python 3 and JDK 17 or newer against the reviewed frozen checkout.

```sh
python3 -IB scripts/privacy/instagram-review/test.py "$FROZEN"
```

The offline test pins the two implementation files and replays their grouping and selection logic. Seven synthetic records yield three persisted records, one provider label counting two, and five simulated clear targets. An outbound grant and a different user stay out of scope. Host stand-ins record checks and targets without changing grants. This does not test the installed UI, Binder enforcement, provider behavior, actual revocation or Instagram data.

A separate [Settings candidate](owner-access.md) now asks for confirmation before clearing these grants for Instagram. The change has passed offline tests only.
