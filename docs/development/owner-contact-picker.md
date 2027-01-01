# Choosing one contact data row in Owner

**Source-reviewed, device not tested.** For Instagram, keep Contacts denied in Settings → Apps → Instagram → Permissions. Disable contact syncing inside the app if available. For the least disclosure, enter just the intended value manually where possible. Denying Contacts doesn't remove data already copied or uploaded.

An app that implements Android's [specific contact data picker](https://developer.android.com/guide/components/intents-common#Contacts) can ask the user to select one phone number without broad Contacts access. The recipient chooses whether to implement that action. A user cannot make this satisfy a demand for READ_CONTACTS, and we haven't verified that Instagram offers this flow. No profile, privileged app, Google service or framework change is required for a cooperating app.

## What stock Lineage 23.2 grants

The following paths refer to the frozen Android 16 sources.

* Under `packages/apps/Contacts`, the manifest exports `.activities.ContactSelectionActivity`. In `src/com/android/contacts`, `list/ContactsIntentResolver.java` handles ACTION_PICK with Phone.CONTENT_TYPE. For a normal local phone entry, `list/PhoneNumberListAdapter.java#getDataUri` appends the phone data ID to Data.CONTENT_URI. `activities/ContactSelectionActivity.java#onPickDataUri` and `returnPickerResult` return that URI with FLAG_GRANT_READ_URI_PERMISSION alone. Remote directories, other MIME types and other picker implementations are outside this assessment.
* The `packages/providers/ContactsProvider` manifest permits URI grants. `frameworks/base/core/java/android/content/ContentProvider.java` allows the URI grant check on the read path. `ContactsProvider2.java` in the provider's `src/com/android/providers/contacts` handles DATA_ID with a bound Data._ID filter. The ordinary local result is an exact read grant on `content://com.android.contacts/data/<id>`. It does not itself grant write, collection, prefix or persistent access. It grants access to a URI, not an immutable snapshot of its current contents.
* **One row can reveal more than the number.** The recipient controls the projection. Both data projection maps join columns such as display name, lookup key, photo URI, contact ID and raw contact ID. A returned link alone doesn't grant read access to its target. The normal projection also includes account name and type. The narrower map depends on `isDataProjectionRestricted()`, including a flag and `ChangeIds.RESTRICT_DATA_URI_COLUMNS` (437318646, enabled by default after target 36). Don't count on that protection for target 36. Neither map enforces a number-only result. This mechanism cannot replace Contact Scopes for unmodified apps.

## Ending temporary access

Under `frameworks/base/services/core/java/com/android/server`, `wm/ActivityRecord.java` attaches the result grant to the **receiving** activity and removes its grants on removal from history. Closing the picker or pressing Home doesn't establish revocation. The permission applies to the receiving UID during its lifetime. `uri/UriGrantsManagerService.java` checks exact and prefix grants separately and requires a persistable offer for an ordinary app to persist a grant. No per-row revocation control was found in stock Settings.

For an immediate package-wide stop, save work and use Settings → Apps → receiving app → Force stop. `am/ActivityManagerService.java#forceStopPackageLocked` calls `removeUriPermissionsForPackage`, which clears the package's temporary grants for that user, including this Contacts URI. This interrupts the app and does not erase copied data, revoke separate grants to other recipients, or replace denying broad permissions.

## Host verification

Run from the repository root with a JDK supporting release 17 and the audited frozen checkout.

```sh
python3 -IB scripts/privacy/contact-picker/test.py "$FROZEN"
```

The permission-free source client pins the stock system picker component. A private receiving activity checks for denied broad Contacts permissions, no explicit collection read grants on Data and Contacts, an exact local data URI shape, read-only grant flags and a matching URI permission. It requests only the ID column and counts rows without extracting values. It finishes and passes a status code to the launcher. No returned URI is forwarded or saved. The check does not prove that every other URI is inaccessible.

Host results include javac against the pinned public API 36 jar, manifest and source checks, and 28 URI and grant policy cases. Host tests do not exercise Android Binder, provider access, activity lifetime or actual revocation. No APK was built, signed or installed.

For future device validation use an isolated synthetic address book. Verify cancellation, then select a local test phone entry and expect the one-row status. Verify with separate instrumentation that the exact grant disappears after the receiving activity leaves history, and that a controlled force stop clears an outstanding test grant. Never log a URI or dump real contacts or grants. If the picker differs, the client should report failure without requesting broader access.
