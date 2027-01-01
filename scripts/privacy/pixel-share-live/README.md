# Disposable Android 16 pixel-sharing trial

This checks the production codec and temporary copy provider across three ordinary app UIDs. It uses one built-in synthetic 3 × 2 PNG. The test never opens a picker, chooser, gallery, contact, external file or network connection. It neither requests Android permissions nor requires root. There is no Instagram interaction.

## Offline build

From the repository root, supply the frozen Lineage tree, its matching stock output directory, the existing scripts/android-lab offline dependency cache and a fresh private mode 0700 scratch directory outside the checkout. See the sibling pixel-share helper for the production input. Use the same JDK 21, SDK 36 and stock host tools.

```sh
TMPDIR="$scratch" python3 -IB scripts/privacy/pixel-share-live/test.py \
    "$frozen" "$stock_out" "$host_deps" "$scratch" KEEP_UNSIGNED
```

Omit KEEP_UNSIGNED for a test-only run. With that argument the helper writes donor-unsigned.apk, reader-unsigned.apk and witness-unsigned.apk once, mode 0600. No signing, installation or device code runs on the host. The tool pins the source hashes of Pixels.java and CopyProvider.java and substitutes only the disposable package namespace and corresponding provider authority. It checks the compiled manifests, traces DEX references against public SDK 36, and compares two independent builds per APK.

Nine Android 16 Robolectric tests cover production decode and encode with legacy graphics, every single-byte low-bit mutation of the output, trailing bytes, a different valid RGB payload, stale reads, caller checks, malformed grants, witness intent shape, strict denial semantics, explicit trial selection and retained-read classification. The deadline test advances elapsed time across the exact 120-second boundary with the main looper paused, so the production callback must reject reads independently of scheduled cleanup. A host pass cannot prove Android process boundaries, native graphics behavior, AppFuse proxy file operation or ActivityManager grant enforcement.

## Optional reviewed lab run

Use an unlocked, isolated Android 16 API 36 Owner test environment. Preflight the three IDs and the authority org.redmagicworkstation.pixellab.copy for collisions. Stop if any already exist. Have the lab operator align and sign all three fresh APKs with one new throwaway key used only for this test. Verify each signature, install only these three as new test packages with the test-only option and no permissions granted, and keep the screen unlocked. Do not reuse release keys. No existing app needs to be replaced or changed.

| Package | Incoming guard |
| --- | --- |
| org.redmagicworkstation.pixellab.donor | Caller must hold android.permission.DUMP, as the ADB shell does on this Lineage build |
| org.redmagicworkstation.pixellab.reader | Exact donor calling package, initial calling package and UID |
| org.redmagicworkstation.pixellab.witness | Exact reader calling package, initial calling package and UID |

The donor does not request DUMP. Activities have no implicit filters. Each app verifies three distinct ordinary Owner UIDs, test-only flags, API target, no shared UID declaration, no requested permission list and one matching current signer with no rotation. Each lists only its two peers for package visibility. No input URI or file supplied to the donor can select an image. The recipient activities check the Android caller before inspecting the request. This assumes trusted, immutable lab installs for the duration of the test.

Choose one command below for a fresh trial. Run only one at a time. Close a completed donor with Back before another run and check that no previous instance remains. Discard interrupted trials. Keep the test screen unlocked throughout, especially for expiry. During the expiry run only, the visible reader window keeps the screen on. Closing it clears the flag. No wake lock or change to sleep settings is needed.

```sh
component=org.redmagicworkstation.pixellab.donor/org.redmagicworkstation.pixellab.Donor
# Explicit revoke, normally a few seconds
adb shell am start -W -n "$component"
```

For the separate automatic expiry trial allow just over two minutes.

```sh
component=org.redmagicworkstation.pixellab.donor/org.redmagicworkstation.pixellab.Donor
adb shell am start -W -n "$component" --es trial expiry
```

After the donor returns, query only the aggregate result.

```sh
adb shell dumpsys activity "$component" | grep 'PIXEL_LIVE '
```

Expect one fresh result matching the selected mode. The donor displays the same status. Intermediate statuses, interruptions, multiple instances, missing results, timeouts and failures are inconclusive or failed. Donor and reader timeouts are 25 and 18 seconds for explicit revoke, 155 and 145 seconds for expiry. These main-thread timers cannot interrupt a blocked Binder call or a suspended process. If stalled, end the lab session and remove the three test apps. Avoid broad logcat and activity dumps. The apps emit no tokens, image data or file names in status. Android itself may record denied attempts against the synthetic URI.

## Meaning of a measurement

1. The production ImageDecoder and encoder processed a tagged RGBA sample. A separate verifier checked PNG framing, CRCs, the only allowed chunks IHDR, IDAT and IEND, RGB format, exact dimensions, exact inflated rows and no trailing data. The transparent pixel becomes white, half-transparent black becomes gray, and the input comment is gone.
2. An explicit ACTION_SEND carried one exact random copy URI in both ClipData and EXTRA_STREAM with only a transient read grant. The reader checked its access bits, absence of persisted grants and the full output using the independent verifier.
3. The witness received only a UUID string. It reconstructed the same URI without a grant, checked denial of read and write permission, and required an actual SecurityException opening it. Missing files, null handles and generic IO errors do not count. The reader then opened and verified the image again while the donor still held it active.
4. The reader opened a separate descriptor without reading from it. A private Binder callback either requested immediate revocation or started the waiting phase. In expiry mode the donor checked availability near 110 seconds and the reader verified another fresh copy. The provider's own two-minute timer handled cleanup. The donor required invalidation between 120 and 130 seconds after publication. No explicit stop occurs on the successful expiry path before measurement.
5. In the still-running reader activity, both permission bits had to be denied and a fresh open had to throw SecurityException. Only then did the reader attempt a single unbuffered one-byte Os.read on the untouched descriptor, close it and return a fixed observation code.

A result starts with `PIXEL_LIVE REVOKE_FRESH_DENIED_HELD_` or `PIXEL_LIVE EXPIRY_FRESH_DENIED_HELD_`. The suffix describes only that retained descriptor.

| Suffix | Observation |
| --- | --- |
| DENIED | Read returned ENOENT, EACCES or EPERM. No byte was returned. |
| EOF | Read returned zero. The reason is unknown. |
| BYTES | A byte was still readable. Kernel buffering is possible. This is a privacy limitation even though the fresh open failed. |
| IO | A different I/O error occurred. The retained-read test is inconclusive. |

There is no blanket success status. No test can recall previously copied bytes. This measures one descriptor on one build and does not test recipient forwarding, picker or chooser behavior, arbitrary media or external apps. It does not implement Storage Scopes.

## Cleanup

After confirming these are exclusively the new lab installs, remove only these packages and discard the lab signing material and test artifacts. No persistent permission changes, shared storage or background service need restoration.

```sh
adb uninstall org.redmagicworkstation.pixellab.witness
adb uninstall org.redmagicworkstation.pixellab.reader
adb uninstall org.redmagicworkstation.pixellab.donor
```
