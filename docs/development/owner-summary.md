# Finding Instagram’s saved file access

The later [Compose update and phone trial](owner-spa.md) cover the active App info screen on LineageOS 23.2. The results below apply to this intermediate build.

Open **Settings → Apps → Instagram → Storage & cache**. The proposed App info hint keeps the storage size and adds one line of guidance.

> Check for saved file access even if photo access is off.

Android grants for individual files and folders can remain after you deny broad photo access. The stock storage screen can group saved grants by provider. It can also show nothing, for example when a grant is temporary or its provider cannot be resolved. An empty list gives no assurance that Instagram lacks file access. See [the confirmation dialog](owner-access.md) for what **Review access** can clear. Visit **Permissions** separately to change photo access.

## Scope

The [overlay](../../scripts/privacy/owner-summary/stage.py) uses the app entry already on screen. The hint appears only for an installed, ordinary Owner app named `com.instagram.android`. It uses the package name as a display condition without checking publisher identity. It makes no claims about actual grants and never reads files, enumerates providers, stores identifiers or changes permissions. The existing storage controller still handles taps. Applying this overlay adds one text resource and changes one method. The [Owner access overlay](owner-access.md) provides the separate confirmation on the destination screen.

## Offline verification

Set `FROZEN` to the reviewed LineageOS 23.2 source root and `WORK` to a private directory outside it. Use the generated files alongside the existing Settings overlays in a separate build tree. For the package comparison, point `PREVIOUS` at the reviewed access-dialog APK, `CANDIDATE` at its rebuilt successor and `TOOLS` at the directory containing aapt2 and zipalign.

```sh
umask 077
python3 -IB scripts/privacy/owner-summary/test.py "$FROZEN" "$WORK"
python3 -IB scripts/privacy/owner-summary/stage.py "$FROZEN/packages/apps/Settings" "$WORK/overlay"
python3 -IB scripts/privacy/owner-summary/verify_apk.py "$PREVIOUS" "$CANDIDATE" \
    --tools "$TOOLS" --dexdump "$FROZEN/prebuilts/sdk/tools/linux/bin/dexdump"
```

The host replay passed loading, internal and external storage results, ten repeat refreshes, missing or changed packages, other users, system and instant apps, and the unchanged destination. It compiled the actual controller methods with a simulated storage loader and an English formatter. Standard and expressive SettingsLib summaries allow ten lines with wrapping and no explicit ellipsizing. The English sample used 3–4 lines at 14 px and 5–8 at 28 px in a Roboto host estimate with 200–250 px available for text. Android rendering, other languages and device behavior still need verification.

## Unsigned build result

The host comparison passed for these aligned APKs.

| Build | SHA-256 |
| --- | --- |
| Owner access confirmation | 0eb00d6d7e6f2f2348d8ec82edb7134d4597a710b68822811df51a30e6fb9e29 |
| Confirmation plus storage hint | c7e667e48858a771782755b307027bea550e0cf2bf8389a14c86021046bad119 |

ZIP and DEX inventories, selected layouts and manifest matched. The only added resource name was the hint. All 49 checked default strings matched. The optional dexdump check confirmed that the compiled method references the target package and text resource and makes the expected calls. Both compiled summary frames also matched the previous APK byte for byte. The checker rejected the previous APK when substituted for the new one.

Verify signing, rollback and live behavior separately. To remove the hint from a build, omit this overlay and rebuild the prior source combination.
