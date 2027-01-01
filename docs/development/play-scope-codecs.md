# Scope selection validation for a single Owner

This host experiment hardens the disabled source preview independently of Google Play. It adds no editor, permission, API, SELinux rule or runtime grant. Android's photo picker and selected media access remain the first choices for everyday sharing. Neither Storage Scopes nor Contact Scopes is ready for device use.

## Where validation applies

* `GosPackageStatePmHooks.set` checks the result of the existing caller filter after shared UID rejection. A malformed effective update returns false before changing settings, scheduling persistence or notifying processes. This preserves the previous selections. A failed edit **does not revoke an old grant**. A future editor must report failures and reload state.
* `GosPackageStatePersistence` validates both current and legacy restores. A malformed selection becomes null, the existing empty representation. The other selection and enable bits survive. Current XML uses the same nullable hex accessor as the legacy path. The scope limits apply after the parcel or XML layer has obtained the bytes.
* Each decoder rejects an entire malformed list without exposing a valid prefix. Null encodes an empty selection. The field cannot carry an unknown version, a noncanonical empty list or trailing garbage. No selection contents are logged.

### Version 0 compatibility

The [upstream storage validator](https://github.com/GrapheneOS/platform_packages_modules_Permission/blob/920951f93a929e6af14faedd839a23bc0be3680a/PermissionController/src/com/android/permissioncontroller/sscopes/StorageScopesUtils.java) limits paths to 4,096 UTF-8 bytes. The [editor](https://github.com/GrapheneOS/platform_packages_modules_Permission/blob/920951f93a929e6af14faedd839a23bc0be3680a/PermissionController/src/com/android/permissioncontroller/sscopes/StorageScopesFragment.java) compares full entries. Identical paths with different combinations of write and directory bits are preserved. The codec accepts up to 20 entries and checks the two defined bits before narrowing to short. Each path must be well-formed, absolute and normalized. We deliberately reject the root, trailing separators, empty segments, NUL, dot and dot-dot segments. Existing noncanonical paths would require reselection.

The wire format uses Java modified UTF-8. A supplementary character takes six bytes on this wire and four in standard UTF-8. The decoder bounds each length prefix at 6,144 and checks the remaining bytes before calling `readUTF`. It verifies a canonical round trip. The complete blob must fit 65,535 bytes, the limit of `frameworks/libs/modules-utils/java/com/android/modules/utils/BinaryXmlSerializer.attributeBytesHex` in the frozen tree. An editor must check this aggregate limit even when each entry fits.

The [contact selector](https://github.com/GrapheneOS/platform_packages_providers_ContactsProvider/blob/7f1cf78020da7267556e1cad40a82bcf67674866/src/com/android/providers/contacts/ContactScopesUiHelper.java) returns provider row IDs. The frozen ContactsDatabaseHelper uses auto-increment keys for groups, contacts and data. Group, contact, phone number and email blocks use distinct type tags in increasing order. Each block has a positive signed 32-bit count and positive signed 64-bit IDs. IDs may repeat across types and retain insertion order within a type. Duplicates within one type are invalid, matching the editor's two-argument ArrayUtils.appendLong. At most 100 IDs are accepted across all four blocks. The decoder bounds the total size at 821 bytes and checks the available bytes and remaining count before reading each block.

## Host verification

Run with the original internalized disabled overlay as input. The four source hashes deliberately reject a second application. The class directories come from the existing host framework and services compile. No Android checkout is modified.

```sh
python3 -IB scripts/play-merge/scope-codecs/test.py FROZEN OVERLAY5/tree OUT CORE_BUILD
```

For integration, call the transform after API internalization, before computing the inventory. Here `HERE` is the play-merge script directory.

```python
from runpy import run_path
files = run_path(str(HERE / "scope-codecs/codecs_guard.py"))["transform"](files)
```

On the reviewed input the overlay digest changed from `a2544c6dd687ef2e28fd16f23f3de9134b169dcad11503c78d1c6040bc6afe39` to `dfb64b3c22bb1086e0cd13981e65403c22f38b88f0ba9cb97c94ea8ebad5c599`. Recompute after combining with any other changes.

The run compiled all four transformed Java classes against Android dependencies first. Four input drift checks, the setter order check and 2,901 JVM assertions passed. Assertions include every incomplete byte prefix of one full storage selection and one single-block contact selection, contrary counts, malformed paths, conflicting flags, duplicate IDs, 64-bit extremes and mixed valid and invalid restores. The host substitutes a data-only package state to avoid initializing Android IPC and supplies typed attributes through a parser proxy. The actual codecs and both persistence read methods run. The PM setter is compiled and its source ordering checked only. The existing general compile harness reads donor files separately.

## Remaining boundaries

Volume membership, real file resolution, caller identity and actual contact membership still depend on Android and provider enforcement. A syntactically valid substitution, including truncation precisely between complete contact blocks, is indistinguishable from a smaller valid selection in version 0. There is no authenticity check in this format. Test actual binary XML and parcel handling, permission revocation and cache invalidation across open handles, process death, package changes and reboot with synthetic rows and files before enabling any feature. Confirm shared UID denial and ordinary Android behavior with both scope flags off.
