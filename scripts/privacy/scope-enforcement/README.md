# Owner gallery access after deselecting app-created photos

An app like Instagram can save a photo to shared media and read it through ownership. Removing the app's selected-library grant and removing ownership are separate operations. This is a gap in the earlier [selected storage tests](../../../docs/development/play-storage.md), which exercised reads and simulated deletion of grant rows. Keep broad media, all-files and contact access denied. Use the system picker or share a single item when the app supports that workflow. Neither requires a second Android user.

## Frozen Lineage Android 16 behavior

Paths below are relative to `packages/providers/MediaProvider`. Java provider classes are under `src/com/android/providers/media`.

* `MediaProvider.java:514–522,703–708` requires Android 16+, compatibility change 310703690 (default target SDK 36+) and the owned-photos flag. The frozen `build/release/aconfig/bp2a/com.android.providers.media.flags/revoke_access_owned_photos_flag_values.textproto` enables the flag. The installed module, effective compatibility state and Instagram target SDK remain unverified.
* In selected-library permission mode, `photopicker/v2/sqlite/MediaProjection.java:261` counts ownership for the package group and user alongside current grants when enabled. In the Kotlin picker, `features/selectionbar/SelectionBar.kt:99–134` hides the Clear All button for this action when the flag is enabled. `MainActivity.kt:575–606` dispatches explicit deselections or an all-grants request before adding selected items. These Kotlin files were reviewed and pinned, with no UI execution.
* `apex/framework/java/android/provider/MediaStore.java:6077–6115` sends no URI list for the all-grants request. `MediaProvider.java:7853–7916` skips its bulk operation in owned-photos mode and only processes explicit URI lists there. That helper alone cannot verify loss of access. This finding does not imply that Android Settings' Deny action is ineffective. AppOps changes follow a separate listener at `MediaProvider.java:720–795`.
* Explicit deselection in that mode also calls `FilesOwnershipUtils.removeOwnerPackageNameForUris`. It clears the owner and advances the generation on matching file IDs within the UID's package group and user. It keeps file rows. Shared UIDs are a practical limit on package isolation.

## Reproduce offline

Use the prepared [Android 16 host dependencies](../../android-lab/README.md), Python 3.11+ and a separate private scratch directory. Run from the project root.

```sh
python3 -IB scripts/privacy/scope-enforcement/test.py "$FROZEN" "$HOST_DEPS" "$SCRATCH"
```

Four Robolectric tests run frozen MediaStore method bodies through a local ContentProvider and frozen provider dispatch. They cover refusal for an unauthorized caller, both legacy operations, an empty list and bulk request with the change enabled, and 51 explicit items across two batches. Python SQLite replays statements from the frozen ownership helper. Three matching rows change, including a shared-UID sibling and the second batch. Another package, a different user and an unselected row retain their ownership and generation. No personal media is used.

The fixture substitutes picker authorization, compatibility state, UID mapping, grant deletion, telemetry and the database helper. It checks calls to grant removal. The SQLite replay checks the generated predicate and parameters using a synthetic generation and fixed update assignments after checking the actual ContentValues. It does not exercise Android database transactions, Binder identity, AppOps dispatch, app restarts, cache invalidation, FUSE, independent URI grants or existing descriptors.

## Next validation

Use a disposable target-36 app with two generated shared images, one created by the app and one by a separate fixture. Confirm the owned item appears preselected, deselect it explicitly while keeping another selection, and compare fresh MediaStore queries, fresh opens and direct path reads before and after restarting the app. Check that the creator's access changed while the file still exists. Keep separate URI grants out of this test. Only consider additional scope enforcement for a measured gap. Existing copies in private app storage remain outside this control.
