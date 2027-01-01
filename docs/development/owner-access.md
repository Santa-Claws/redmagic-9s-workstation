# Confirm before clearing Instagram file grants

**Experimental, offline only.** The [current Settings screen](instagram-review.md) clears access immediately. Do not tap **Clear access** to inspect grants on the current phone.

The [source changes](../../scripts/privacy/owner-access/) add one confirmation to Owner’s existing **App info → Instagram → Storage & cache** screen. When Android exposes its saved grant list, **Review access** opens an explanation. **Cancel**, Back or leaving the screen keeps grants intact. **Clear access** in the dialog requests the stock package-wide clear and refreshes the same list. Re-share a file later if needed. There is no automatic undo.

## Why this control

The separate **Permissions → Photos and videos** setting controls media access. Keep Contacts denied and use the existing system picker or selected media access where supported. Denying broad permissions can leave explicit shares in effect. In the reviewed Android branch, Settings lists persisted URI grants by provider and hides the button when the list is empty. The actual clear reaches temporary grants too. A single listed grant might cover a folder. This discrepancy makes immediate clearing risky for ongoing shares and uploads.

This change adds no privilege, storage scan, contact access, service, database or additional app. It leaves the existing list and package-wide revoke implementation intact. No individual URI selection or automatic clearing is provided. A temporary-only grant can remain invisible. Already-open handles, private copies, uploaded files, broad library access and future grants remain separate concerns. This is a safeguard around one Settings action. Full Storage Scopes and Contact Scopes still require separate enforcement.

## Source audit and guardrails

- In Settings, `AppInfoBase` resolves package and user. `AppStorageSettings.refreshGrantedUriPermissions()` renders the existing list. `clearUriPermissions()` calls `ActivityManager`, then `UriGrantsManager` uses the context user. In `UriGrantsManagerService`, the target-only removal includes persistable and temporary modes.
- The patch matches `com.instagram.android` for user 0. The fragment must be resumed and its button visible and enabled. Existing admin support takes precedence. A fresh policy check and package lookup run both before showing and when confirming. UID, installation and update times must match. Pause invalidates the dialog. Stale confirmation does nothing. Return to App info to refresh the screen.
- The target is the installed package name, without publisher verification. The check and the stock clear are separate calls. Grants added before the clear may also be removed. A package replacement between those calls cannot be excluded. The action provides neither a grant snapshot nor an atomic per-install transaction.

## Reproduce offline

Set `FROZEN` to the reviewed source root with the SDK and AndroidX prebuilts. Set `WORK` to an existing private scratch directory outside the source. Use JDK 17 or later. From this repository run

```sh
umask 077
TMPDIR="$WORK" python3 -IB scripts/privacy/owner-access/test.py "$FROZEN"
python3 -IB scripts/privacy/owner-access/stage.py \
    "$FROZEN/packages/apps/Settings" "$WORK/overlay"
```

The generator pins both Settings inputs and requires a new output directory. It writes just the changed Java file and new resources. The test checks the framework and API inputs, output guards and resource references. It compiles the new methods against API 36 system and AndroidX libraries in a small host and executes the staged click handler and dialog methods against synthetic lifecycle and package state. Cases include cancel, pause, repeated confirmation, uninstall, reinstall, update, policy change, user mismatch and other apps.

The standalone overlay must be merged into a separate candidate Settings tree before building. Do not overwrite edits to the same file. For rollback omit these two changes from the candidate. No device changes are needed for these tests.

## Full package check

A private overlay on the expanded Settings build compiled and aligned successfully. Add the new XML to the app resource inputs when reusing a frozen build graph. The ordinary source tree and the installed privileged package stayed unchanged. Check the candidate against the previously verified expanded-row APK with the same Lineage host tools.

```sh
python3 -IB scripts/privacy/owner-access/verify_apk.py "$EXPANDED_APK" "$CANDIDATE" --tools "$HOST_BIN"
```

The unsigned candidate matched 48 default strings. Exactly three resource names and three compiler-generated dialog callback types were added. ZIP payload names, the manifest and the selected App info, data usage and Nubia XML layouts matched. This checks inventory and selected markers. It does not establish method equivalence across the whole package.

[Twelve Android 16 host cases](owner-access-runtime.md) now cover stale positive and negative button events, policy changes, refresh and grant isolation. The corrected unsigned package adds a dedicated negative-button callback. The verifier rejects the earlier two-callback build.

**Still untested** are rendered text, installed AppCompat callbacks and device behavior. Before deployment, use a disposable test environment with synthetic files to check navigation, policy, cancellation, rotation, normal confirmation and refresh. Verify unrelated apps retain their grants. Keep testing separate from personal shares.
