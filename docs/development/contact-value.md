# Share one phone number or email in Owner

**Frozen Lineage 23.2 source and host checks passed. The phone UI and recipient are untested.** No additional app or Contacts permission is needed for this route. Keep Instagram's Contacts permission denied.

1. In Contacts, open an editable entry and tap **Edit**. Leave the record unchanged.
2. Long-press inside the phone or email field. Select just the intended characters. Check both ends of the selection, especially for extensions, labels or addresses with a name in the field.
3. Choose **Share** on the text selection toolbar, possibly under its overflow menu. Avoid the contact card's Share command, which sends a vCard. Check the preview before choosing a trusted destination that accepts plain text. Cancel on any mismatch.
4. Return to Contacts and exit the editor without saving changes. If the entry is read-only, Share is missing, or the receiving app lacks a plain text action, enter the intended value manually where possible.

This sends the selected string without using the clipboard. The system chooser can process that text and the destination can retain or upload it. A keyboard or accessibility service may see editor content. Avoid this route with an untrusted input method. A phone number or email address can itself identify someone. This does not satisfy an app demanding address-book access or establish that Instagram accepts shared text.

## Source path

* In `packages/apps/Contacts/src/com/android/contacts`, `model/account/FallbackAccountType.java` lines 133–151 configure separate phone and email fields. `editor/KindSectionView.java` lines 437–449 and `EditorUiUtils.java` lines 72–113 route both through `text_fields_editor_view`. `TextFieldsEditorView.java` lines 299–346 create an EditText per field and populate it from that column. Formatting can change the displayed string.
* Under `frameworks/base/core/java/android/widget`, `Editor.java` lines 4798–4801 add the selection Share command when `TextView.canShare()` allows it. This depends on activity context, provisioning, enabled text sharing and a copyable selection. The framework resource defaults to enabled. Runtime overlays and account-specific editors can differ.
* `TextView.java` lines 12332–12360, 15335–15337 and 15810–15822 convert the selection to a String, trim it to parcel size and send it in EXTRA_TEXT with ACTION_SEND and `text/plain` through a chooser. There is no contacts URI, stream, name, row ID, lookup key or additional contact field attached by that method. `app/Instrumentation.java` and `content/Intent.java` lines 13429–13492 allow the same text in ClipData. The implicit read-grant branch requires a stream. The stock contact-card action in `quickcontact/QuickContactActivity.java` lines 2528–2534 instead builds a vCard URI containing a lookup key.

The [picker](owner-contact-picker.md) gives a recipient a temporary row URI. A recipient can request [joined metadata](play-contact-provider.md) from such a row. The [one-number provider experiment](play-contacts-provider.md) models a limited query with a checked snapshot. Text selection needs neither a grant nor a provider change. It offers no persistent Contact Scopes behavior and cannot recall delivered text.

## Offline evidence

From the project root with JDK 17 or newer and the reviewed source tree, run

```sh
python3 -IB scripts/privacy/contact-value/test.py "$FROZEN"
```

The test pins 11 source and resource files and runs five extracted TextView method bodies. It substitutes the Intent type name and resource constant. Fifteen cases cover synthetic phone and email strings, both selection directions, partial or absent selection, password protection, unavailable activity context, provisioning, configuration and missing editor. Host substitutes capture the outgoing intent and model short strings, menu conditions and chooser calls. Contacts binding and ClipData migration are source checks. No Android components run. No provider records, real selections, system chooser behavior, target suggestions or delivered extras are inspected.

For a number or email on a read-only contact, see the [clipboard sharing checks](contact-boundary.md) and what else may see the copied value.
