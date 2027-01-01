# Share one photo without sending its original file

**Experimental.** The [Pixel Share app](../../scripts/privacy/pixel-share/) is unsigned and marked test-only. Its image and temporary grant path passed a synthetic Android 16 device trial. The full picker UI and Instagram remain untested. The aim is to keep Instagram's Photos and videos, All files access and Contacts permissions denied while offering one reviewed picture to a recipient that accepts PNG shares.

## Why an extra step helps

On the frozen Lineage 23.2 source, App info delegates permissions to PermissionController (`packages/apps/Settings/src/com/android/settings/applications/appinfo/AppPermissionPreferenceController.java`, lines 132–137). Its media dialog can select more photos or redirect to the picker (`packages/modules/Permission/PermissionController/src/com/android/permissioncontroller/permission/ui/model/grantPermissions/StorageGrantBehavior.kt`, lines 50–77). Those controls address access to files. They do not specify what bytes the user hands to a recipient.

The built-in Glimpse option in `packages/apps/Glimpse/app/src/main/java/org/lineageos/glimpse/ext/Intent.kt`, lines 12–34, sends the item's URI with a read grant. Providers may redact some fields. Glimpse's intent builder itself does no conversion. The [existing sharing trial](share-trial.md) verifies temporary grant behavior for short markers. The [Owner warning](owner-settings.md) concerns potential location access in the library. Neither creates a new image from just pixels.

## Intended flow

1. Open **Tiro Pixel Share** in Owner and tap **Pick a photo**. Only the system MediaProvider picker is accepted. Back cancels. Choose one local, still JPEG or PNG. A cloud URI, another user, multiple items, unexpected clip, write grant or missing read grant stops the flow.
2. Review the reduced copy. The preview is decoded from the outgoing PNG. Check visible faces, text, landmarks and reflections. Back before **Share this PNG** cancels without publishing.
3. Tap **Share this PNG** to offer a temporary copy to the Android Sharesheet. Choose only a trusted target. The chooser itself can read the copy before you select a target. If the intended destination is missing or rejects the file, cancel. There is no fallback to the original.
4. To end access early, return to Pixel Share and tap **Stop sharing** or use Android Back there. Cancelling the chooser alone leaves the copy available. Closing or recreating the sender, including on rotation, invalidates the token and requests revocation. A subsequent share replaces the old token.

Decoding and then reviewing each have a two-minute timeout. A new two-minute limit starts when the copy is published. The app checks elapsed time on resume and button presses, and the provider checks it on each read callback. Android can delay cleanup during sleep. Previously copied or buffered bytes cannot be reliably recalled.

The live phone resolved this request to Lineage's system PhotoPickerActivity without opening the gallery. Local-only and JPEG/PNG picker hints are advisory. The sender checks returned URIs, grants and the type and dimensions reported by ImageDecoder.

## Boundaries

* The manifest requests no permissions. The launcher ignores incoming streams. There is no MediaStore search, persistent grant, app file, log of the selection, clipboard or background service. Android may keep a temporary source grant for the receiving task. The system picker can display other photos. The app accepts only the local Owner URI form from `packages/providers/MediaProvider/src/com/android/providers/media/PickerUriResolver.java` lines 352–369. The legacy `photopicker/data/PickerResult.java` lines 41–70 can duplicate one URI in ClipData and offer persistence.
* The decoder limits encoded input to 12 MiB, header size to 12,000 pixels on either axis and 50 million pixels overall. It requests software sRGB decoding with a maximum output edge of 1,440 pixels. The encoder composites transparency onto white and emits only PNG IHDR, IDAT and IEND. Original metadata, additional frames, location tags, names, camera comments, original URI and paths have no output field. Color, size, transparency and quality can change. The copy still reveals pixels, dimensions and an association with this app. It offers no protection against information encoded in pixels.
* A private provider serves only the current random URI in memory. It offers a generic filename and byte length. It checks the token again inside the proxy descriptor callback. No write, prefix or persistable grant is offered. `frameworks/base/core/java/android/content/Intent.java` lines 1102–1136 describe the chooser's own copy of the grant. The system may cache content. A receiver can save or upload it. Revocation and in-process invalidation are separate. Process death invalidates the map, and large decodes can still cause memory pressure.
* This does not enforce Storage Scopes, change any permission, disable contact uploads, hide existing media from an app that already has access, or prove compatibility with Instagram. It does not provide a gallery inside Instagram.

## Offline verification

Use the frozen source tree, matching stock output and [prepared Android 16 host dependencies](../../scripts/android-lab/README.md). Scratch must be an existing private directory outside these inputs and the project.

```sh
python3 -IB scripts/privacy/pixel-share/test.py "$FROZEN" "$STOCK_OUT" "$HOST_DEPS" "$SCRATCH"
```

Add `KEEP_UNSIGNED` only to retain the test APK as `pixel-share-unsigned.apk` in scratch. An existing destination is refused. The builder never signs, installs or downloads anything.

Two public SDK 36 builds produced identical unsigned APK SHA-256 `bbaf50f2c5c4cfb96296c686ffa3d6f04127a1cca3484ed956a7b9625b5576e7`. D8, TraceReferences and compiled manifest checks passed. All 21 API 36 Robolectric tests passed. They cover picker requests and cancellation, unsolicited delivery, local selection and grants, chooser Parcel contents, alpha, independent PNG parsing and ImageIO decoding, bounds, provider metadata, write refusal, proxy callback reads, token replacement, Stop, Back, activity recreation, late decode completion and separate review and share deadlines. Host fixtures dropped a synthetic PNG comment and produced identical output from equivalent JPEGs with and without a test EXIF field. Native JPEG orientation, colors and peak memory use remain untested.

## Android 16 device result

On the December 25 tiro build, the [disposable trial](../../scripts/privacy/pixel-share-live/) used three distinct Owner application UIDs, a shared one-use test signer and zero requested permissions. All three unsigned builds reproduced, nine host tests passed and installed hashes matched the signed copies. Only the generated image and an explicit offline recipient were used. No gallery, accounts or real sharing targets were opened.

The donor ran Android ImageDecoder and the production encoder. An independent check confirmed the exact RGB pixels, including transparent and partially transparent cases, and removal of the sample comment. The reader opened the copy, a witness could not open the same URI without a grant and the reader opened it again. Only the reader had a temporary read grant. It then opened another descriptor and left it unread.

| End of access | New open in the same reader | First one-byte read on the held descriptor |
| --- | --- | --- |
| Explicit Stop | Denied | Denied |
| Automatic two-minute expiry | Denied | Denied |

The reader also opened and verified the image shortly before expiry. After the deadline it issued the same two tests before finishing the activity. The donor reported the expiry result at 121 seconds. The trial packages were removed and their absence verified. SELinux remained enforcing.

These measurements concern a single image and descriptor pattern on this build. A recipient can read, cache, forward or save bytes before expiry. There is no way to retract those bytes. The real picker, chooser, JPEG orientation, maximum-size photos and Instagram import remain untested. A subsequent end-to-end test should use a generated photo and verify that the original and its siblings remain private.

See the [Lineage ownership check](../../scripts/privacy/scope-enforcement/) for a separate case in which an app already created a photo.

## Real picker test fixture

The [offline Cuttlefish trial](../../scripts/privacy/pixel-picker-vm/) uses two different synthetic originals, a stock photo picker and a separate recipient. The recipient must open the reviewed copy and must fail to open both originals. The donor verifies its originals before removing the pair. The trial never runs on the daily phone.

The five fixture tests and 21 sender tests passed on the host. Each unsigned APK matched a second build byte for byte. The Android picker, visual selection, chooser and live recipient checks remain **not tested**. The Android guest stopped before boot because the controller lacked the Cuttlefish host package. No test APK was installed in that guest.

The [direct Instagram destination prototype](pixel-destination.md) tests restricting a separate share to a verified recipient. The current sender still uses the system chooser.
