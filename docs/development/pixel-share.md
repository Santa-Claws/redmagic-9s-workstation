# Share one photo without sending its original file

**Host-tested candidate only.** The [Pixel Share app](../../scripts/privacy/pixel-share/) is unsigned and marked test-only. No phone or Instagram test has run. The aim is to keep Instagram's Photos and videos, All files access and Contacts permissions denied while offering one reviewed picture to a recipient that accepts PNG shares.

## Why an extra step helps

On the frozen Lineage 23.2 source, App info delegates permissions to PermissionController (`packages/apps/Settings/src/com/android/settings/applications/appinfo/AppPermissionPreferenceController.java`, lines 132–137). Its media dialog can select more photos or redirect to the picker (`packages/modules/Permission/PermissionController/src/com/android/permissioncontroller/permission/ui/model/grantPermissions/StorageGrantBehavior.kt`, lines 50–77). Those controls address access to files. They do not specify what bytes the user hands to a recipient.

The built-in Glimpse option in `packages/apps/Glimpse/app/src/main/java/org/lineageos/glimpse/ext/Intent.kt`, lines 12–34, sends the item's URI with a read grant. Providers may redact some fields. Glimpse's intent builder itself does no conversion. The [existing sharing trial](share-trial.md) verifies temporary grant behavior for short markers. The [Owner warning](owner-settings.md) concerns potential location access in the library. Neither creates a new image from just pixels.

## Intended flow

1. Open **Tiro Pixel Share** in Owner and tap **Pick a photo**. Only the system MediaProvider picker is accepted. Back cancels. Choose one local, still JPEG or PNG. A cloud URI, another user, multiple items, unexpected clip, write grant or missing read grant stops the flow.
2. Review the reduced copy. The preview is decoded from the outgoing PNG. Check visible faces, text, landmarks and reflections. Back before **Share this PNG** cancels without publishing.
3. Tap **Share this PNG** to offer a temporary copy to the Android Sharesheet. Choose only a trusted target. The chooser itself can read the copy before you select a target. If the intended destination is missing or rejects the file, cancel. There is no fallback to the original.
4. **Stop sharing** invalidates the token and requests read-grant revocation. Back after offering a copy or cancelling the chooser does not immediately invalidate it. The provider checks elapsed time on each new read and declines at two minutes. A later share replaces the token. Android may delay timed cleanup during sleep. Prior reads, buffered bytes, redirected grants and copies outside this app cannot be reliably recalled.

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

Two public SDK 36 builds produced identical unsigned APK SHA-256 `6ebee6b743e469c5c0042544b7bcbac39255a58cc8247125fedd9e4368ea222a`. D8, TraceReferences and compiled manifest checks passed. Twelve API 36 Robolectric tests passed. They cover picker launch and cancellation, unsolicited delivery, local selection and grant checks, Android chooser Parcel contents, alpha handling, independent PNG parsing and ImageIO decoding, removal of an embedded synthetic comment, bounds, provider metadata, write refusal, proxy callback reads, token replacement and expiry. The comment test supplies the encoder a bitmap decoded by the host's simulated BitmapFactory. Native ImageDecoder orientation, colors and memory use remain untested.

A future isolated Android 16 trial should use only synthetic photos with known EXIF, alpha and dummy metadata and a separate offline receiver. Verify actual grants, AppFuse seek and expiry behavior, chooser cancellation, decoded pixels and denial of the original and sibling items. Test any recipient separately, without real media or posting. Do not infer Binder, kernel, upload or third-party behavior from the host checks.
