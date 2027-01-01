# Selective storage on tiro

**Host tests passed. Phone enforcement is untested.** Keep Instagram in Owner with broad media and all-files permissions denied. Prefer [Android's photo picker](https://developer.android.com/training/data-storage/shared/photopicker) or an explicit share for single posts. If its gallery requires library access, try [selected photos and videos](https://developer.android.com/about/versions/14/changes/partial-photo-video-access) first. For other file types, use the document picker when the app supports it. Treat previously granted document trees and persisted URI grants as separate access paths. Keep Android media out of the Arch guest by default.

## Lineage audit

The frozen tree already contains selective visual media support. In `packages/providers/MediaProvider/src/com/android/providers/media/`:

* `LocalCallingIdentity.checkCallingPermissionUserSelected` requires selected visual access with both broad image and video reads absent. `AccessChecker` filters supported collections through the media grants table for reads. This doesn't confer edit access.
* `MediaProvider.appendAccessCheckQuery` checks global and collection rights first. For eligible external media it considers selected grants alongside other access, including app-owned media. Selected items are not a ceiling on independently granted access.
* `checkCallingPermissionGlobal` can honor an item URI grant independently. The provider treats picker URIs separately in `checkUriPermission`. A stored URI grant and the selected-library grant table have different lifetimes.
* The AppOps listener invalidates cached identities and can remove stale grants for packages sharing a UID on a read-mode change. A separate scope-only edit needs its own invalidation path.

## Tests and limits

The [merge compile](../../scripts/play-merge/README.md) can source `storage-test.sh` immediately after compiling the MediaProvider hooks. The helper only writes beneath the temporary build directory. It verifies the scope inputs, checks the frozen MediaProvider source hash and compares the selected permission predicate against Lineage. Java runs with the matching existing Soong classes. Python uses an in-memory SQLite database. The inputs contain fictional rows, one empty file and temporary directories.

| Code exercised | Result |
| --- | --- |
| Lineage AccessChecker bytecode and the shared selected-permission predicate | Passed eight grant combinations across six visual/file collection types, with audio excluded and no selected write access |
| Lineage selected, thumbnail and latest-selection SQL | Passed nine result checks before and after two simulated grant deletions, including unrelated package and user rows |
| Lineage global and URI decision methods copied verbatim from MediaProvider | Passed synthetic read, write, ownership, unrelated item, collection and grant removal checks |
| GrapheneOS scope codec, SQL and path tests | Passed writer limit and round trip, three SQL results covering read, write and reduced scopes, exact file checks, a file replaced by a directory, folder descendants, similarly named siblings, SQL wildcard characters and apostrophes |
| Donor identity cache and app self-checks | Confirmed stale decisions when only backing state changes. A fresh identity reflects reduced or empty scope state. The app hook stays enabled in the same JVM |

The harness substitutes package flags, identity inputs, URI matching, context grants and ownership. It uses the actual [donor hook bytecode](https://github.com/GrapheneOS/platform_packages_providers_MediaProvider/blob/967d76aecbb7ad1384ff4c0d6bcb0fa4b00c511f/src/com/android/providers/media/StorageScopesHooks.java) compiled locally and extracts the lazy scope cache from the pinned identity source. It tests Lineage and donor paths **separately**. The SQLite checks use simple rows with distinct selection generations. Grant deletion is simulated directly in SQLite. No Binder, AppOps callback, provider dispatch, FUSE, mounted media or real URI grant runs here.

## Before considering a port

1. Confirm an actual usability gap on synthetic media. The review includes framework hooks and package state, but the frozen MediaProvider has no donor hook wiring. A spoofed permission result alone provides no protection. Keep Storage Scopes independent of Play.
2. Tie any future scope editor to trusted callers and validate limits, flags, volume ownership and canonical paths on both write and read. Scope SQL adds allowed rows. It cannot narrow existing full access. Retain normal location redaction and confirmation dialogs. Review the donor's location, write and dialog exceptions separately.
3. Coordinate state updates with identity and FUSE cache invalidation, process refresh and any independent persisted grants. Test revocation while clients hold cursors and descriptors. Report whether a restart is required. Revocation cannot remove copies already saved by an app.
4. In a disposable Android build, test picker, document, MediaStore and direct paths with synthetic files. Include shared UIDs, profile boundaries, path aliases, removable volumes, metadata, renames, reboot, revocation and Linux sharing. Preserve SELinux enforcement. Keep existing platform controls available as the fallback.
