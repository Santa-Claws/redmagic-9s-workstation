# Share a single value from a read-only contact

Keep Instagram's Contacts permission denied. Prefer [sharing a text selection](contact-value.md) when the field is editable. For read-only entries, typing just the intended characters still avoids the system clipboard. If the **entire displayed value** is safe to copy, Lineage's source also supports this route.

1. Open the contact in Contacts. Long-press the number or email text. Check the menu heading, including any extension, then choose **Copy**. A short tap on the number can start a call.
2. Expand the clipboard preview if needed. Tap its **Share** button. Avoid the contact card's Share button, which can send a vCard.
3. Confirm the preview and recipient. Cancel if the preview differs or the destination does not accept plain text. Instagram's receiving UI is untested. Never enable address-book access to complete this step.

**Copy exposes the value before you select any recipient.** The default keyboard, eligible foreground apps, system clipboard features and history may see or retain it. Cancelling the chooser or dismissing a preview cannot undo that. A number or email alone can identify a person. There is no automatic redaction of extra text, formatting or directional marks.

## What the frozen Android 16 sources show

* Under `packages/apps/Contacts/src/com/android/contacts/quickcontact`, `QuickContactActivity.java` lines 476–490, 552–554 and 750 register Copy before the editability check. Lines 1723–1736 and 1823–1836 pass a formatted number or email as the copy text. `ExpandingEntryCardView.java` lines 757 and 953–980 attach the menu and keep that text separate from row metadata. `../ClipboardUtils.java` lines 38–46 create a plain clip without a sensitive flag.
* Under `frameworks/base/packages/SystemUI/src/com/android/systemui/clipboardoverlay`, `ClipboardOverlayController.java` lines 303 and 513–523 expose Share and dispatch to the intent creator. Both `DefaultIntentCreator.java` and `ActionIntentCreator.kt` convert the plain value into a string. The outer chooser has a read flag. `frameworks/base/core/java/android/content/Intent.java` lines 13429–13499 can migrate the inner text to ClipData. Neither step supplies a contact URI. A real URI clip follows a separate stream path. Clipboard visibility checks live in `frameworks/base/services/core/java/com/android/server/clipboard/ClipboardService.java` lines 1383–1457.
* The phone and SMS actions at `QuickContactActivity.java` lines 1754–1762 and `../CallUtil.java` lines 97–116 and 136–140 send the number itself to a handler. An ordinary telephone URI can initiate a call and the SMS icon opens a message composer. Neither is a value-sharing shortcut. `frameworks/base/services/core/java/com/android/server/uri/UriGrantsManagerService.java` lines 1290–1296 and 1469–1484 reject non-content schemes for URI access grants. This differs from [granting access to a picker row](owner-contact-picker.md), which can reveal joined fields.

## Offline replay

From the project root, with the existing Android 16 host cache, run

```sh
lab="$HOME/redmagic-workstation/.build-local/owner-lab"
c="$lab/companion-lab"
mkdir -p -m 700 "$c/contact-boundary"
python3 -IB scripts/privacy/contact-boundary/test.py "$lab/frozen" "$c/android16-host/input" "$c/contact-boundary"
```

Three Android 16 host tests exercise pinned Java fragments and synthetic data. They check a parcelled chooser after text migration, a content URI control, and the ordinary telephone and SMS constructors against the server's scheme filter. The Kotlin payload is checked in source only. The tests omit cross-user preparation, emergency and SIP handling, later action extras, actual grant decisions and recipient behavior. They never write to a clipboard, launch activities or query contacts. Menu availability, overlays and actual device behavior remain untested.
