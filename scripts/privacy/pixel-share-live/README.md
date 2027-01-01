# Disposable Android 16 pixel-sharing trial

This checks the production codec and temporary copy provider across three ordinary app UIDs. It uses one built-in synthetic 3 × 2 PNG. The test never opens a picker, chooser, gallery, contact, external file or network connection. It neither requests Android permissions nor requires root. There is no Instagram interaction.

## Offline build

From the repository root, supply the frozen Lineage tree, its matching stock output directory, the existing scripts/android-lab offline dependency cache and a fresh private mode 0700 scratch directory outside the checkout. See the sibling pixel-share helper for the production input. Use the same JDK 21, SDK 36 and stock host tools.

```sh
TMPDIR="$scratch" python3 -IB scripts/privacy/pixel-share-live/test.py \
    "$frozen" "$stock_out" "$host_deps" "$scratch" KEEP_UNSIGNED
```

Omit KEEP_UNSIGNED for a test-only run. With that argument the helper writes donor-unsigned.apk, reader-unsigned.apk and witness-unsigned.apk once, mode 0600. No signing, installation or device code runs on the host. The tool pins the source hashes of Pixels.java and CopyProvider.java and substitutes only the disposable package namespace and corresponding provider authority. It checks the compiled manifests, traces DEX references against public SDK 36, and compares two independent builds per APK.

Six Android 16 Robolectric tests cover production decode and encode with legacy graphics, every single-byte low-bit mutation of the output, trailing bytes, a different valid RGB payload, stale reads, caller checks, malformed grants, witness intent shape and strict denial semantics. A host pass cannot prove Android process boundaries, native graphics behavior, AppFuse proxy file operation or ActivityManager grant enforcement.

## Optional reviewed lab run

Use an unlocked, isolated Android 16 API 36 Owner test environment. Preflight the three IDs and the authority org.redmagicworkstation.pixellab.copy for collisions. Stop if any already exist. Have the lab operator align and sign all three fresh APKs with one new throwaway key used only for this test. Verify each signature, install only these three as new test packages with the test-only option and no permissions granted, and keep the screen unlocked. Do not reuse release keys. No existing app needs to be replaced or changed.

| Package | Incoming guard |
| --- | --- |
| org.redmagicworkstation.pixellab.donor | Caller must hold android.permission.DUMP, as the ADB shell does on this Lineage build |
| org.redmagicworkstation.pixellab.reader | Exact donor calling package, initial calling package and UID |
| org.redmagicworkstation.pixellab.witness | Exact reader calling package, initial calling package and UID |

The donor does not request DUMP. Activities have no implicit filters. Each app verifies three distinct ordinary Owner UIDs, test-only flags, API target, no shared UID declaration, no requested permission list and one matching current signer with no rotation. Each lists only its two peers for package visibility. No input URI or file supplied to the donor can select an image. The recipient activities check the Android caller before inspecting the request. This assumes trusted, immutable lab installs for the duration of the test.

Launch just the donor once with no extras. After the donor returns, query its aggregate result.

```sh
component=org.redmagicworkstation.pixellab.donor/org.redmagicworkstation.pixellab.Donor
adb shell am start -W -n "$component"
adb shell dumpsys activity "$component" | grep 'PIXEL_LIVE '
```

The donor displays the same status. Only one fresh **PIXEL_LIVE PASS** counts. Intermediate statuses, interruptions, multiple instances, missing results, timeouts and failures are inconclusive or failed. The donor schedules failure and cleanup at 25 seconds and the reader at 18 seconds. These main-thread timers cannot interrupt a blocked Binder call. The provider has its own 120-second lifetime. If stalled, end the lab session and remove the three test apps. Avoid broad logcat and activity dumps. The apps emit no tokens, image data or file names in status. Android itself may record denied attempts against the synthetic URI.

## Meaning of PASS

1. The production ImageDecoder and encoder processed a tagged RGBA sample. A separate verifier checked PNG framing, CRCs, the only allowed chunks IHDR, IDAT and IEND, RGB format, exact dimensions, exact inflated rows and no trailing data. The transparent pixel becomes white, half-transparent black becomes gray, and the input comment is gone.
2. An explicit ACTION_SEND carried one exact random copy URI in both ClipData and EXTRA_STREAM with only a transient read grant. The reader checked its access bits, absence of persisted grants and the full output using the independent verifier.
3. The witness received only a UUID string. It reconstructed the same URI without a grant, checked denial of read and write permission, and required an actual SecurityException opening it. Missing files, null handles and generic IO errors do not count. The reader then opened and verified the image again while the donor still held it active.
4. A private Binder callback asked the donor to stop the copy and revoke access. In the same still-running reader activity, before finish, the old URI had to lack read and write permissions and a new open had to throw SecurityException. Reader completion alone cannot generate PASS.

This checks a fresh open after explicit revocation. Already copied bytes and buffered reads cannot be recalled. It does not test an open descriptor across revocation on-device, automatic expiry, recipient forwarding, picker or chooser behavior, arbitrary media or external apps. It does not implement Storage Scopes.

## Cleanup

After confirming these are exclusively the new lab installs, remove only these packages and discard the lab signing material and test artifacts. No persistent permission changes, shared storage or background service need restoration.

```sh
adb uninstall org.redmagicworkstation.pixellab.witness
adb uninstall org.redmagicworkstation.pixellab.reader
adb uninstall org.redmagicworkstation.pixellab.donor
```
