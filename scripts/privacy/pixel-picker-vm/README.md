# Real Android picker and chooser trial

Use a **fresh, disposable offline Cuttlefish VM only**. The donor creates two actual MediaStore rows. The production Tiro Pixel Share app runs unchanged under its own UID. A second test app receives one PNG via the system sharesheet. All three packages request zero permissions.

## Offline host check

From the checkout root use two empty private mode 0700 scratch directories outside the repository and input trees. Use the same frozen Lineage tree, stock outputs and android-lab cache as pixel-share.

```sh
TMPDIR="$sender_tmp" python3 -IB scripts/privacy/pixel-share/test.py \
    "$frozen" "$stock_out" "$host_deps" "$sender_tmp" KEEP_UNSIGNED
TMPDIR="$trial_tmp" python3 -IB scripts/privacy/pixel-picker-vm/test.py \
    "$frozen" "$stock_out" "$host_deps" "$trial_tmp" KEEP_UNSIGNED
```

Omit KEEP_UNSIGNED for tests only. Both commands compile against public SDK 36, check DEX references and manifests and compare duplicate builds. The fixture tests include the actual sender's selection parser, codec and outgoing intent. SenderProbe and sender code run only on the host in that test, outside the donor and reader APKs. The independent PNG oracle comes from pixel-share-live and the strict denial probe from media-trial. These host checks do not exercise Android's system picker, chooser, grant propagation or provider enforcement.

## Disposable operator run

Use a dedicated virtual host with no physical USB devices, personal data, accounts, network uplink, shared drives or other Android targets. Start from a known clean, empty Cuttlefish snapshot. The app checks Android 16 SDK 36 userdebug, matching AOSP x86_64 or x86_64_only Cuttlefish phone product and device, recognized virtual hardware and ordinary Owner UIDs. These checks cannot attest that isolation or an empty gallery. If uncertain, stop.

1. Confirm these IDs and the sender's .copy authority are absent. Use a fresh disposable signer for all three aligned lab APKs. Confirm signatures, manifests and hashes against your own build before installing only these as new test-only packages with no permission grants. Use no existing credentials.
   - pixel-share-unsigned.apk supplies org.redmagicworkstation.pixelshare.
   - donor-unsigned.apk supplies org.redmagicworkstation.pickervm.donor.
   - reader-unsigned.apk supplies org.redmagicworkstation.pickervm.reader.
2. In the isolated host only, set VM to the exact local Cuttlefish endpoint. Start the donor once. Only the shell entry requires DUMP on the caller.

   ```sh
   component=org.redmagicworkstation.pickervm.donor/org.redmagicworkstation.pickervm.Donor
   adb -s "${VM:?isolated Cuttlefish endpoint required}" shell am start -W -n "$component" --es vm empty-offline
   ```
3. Keep the screen awake manually. Within three minutes of launch tap **Create RGB and orange minus**. If the reader shows ARMED, tap **Open Tiro Pixel Share**. Tap **Pick a photo**. If anything except the two markers appears, cancel and discard the VM. Pick the multicolor RGB image. Never select the orange minus. Wait for **Review this 3 × 2 copy**.
4. Tap **Share this PNG**. In the actual system chooser choose **VM PNG Reader** only. If the chooser never appears, mark this part untested. Expect PNG_VERIFIED. Tap that button to return, then tap **Stop sharing** in the sender. Its review and grant each have their own two-minute timeout.
5. The donor must show COPY_VERIFIED_ROWS_DENIED. Tap **Remove verified pair**. Require COPY_VERIFIED_ROWS_DENIED_REMOVED on screen or in the single donor status.

   ```sh
   adb -s "${VM:?isolated Cuttlefish endpoint required}" shell dumpsys activity "$component" | grep 'PICKER_VM '
   ```

Cancellation, unexpected content, STOPPED, INCONCLUSIVE, a missing screen or a timeout gives no positive result. Never retry in the same VM. Discard the VM overlay, disposable key and all test artifacts even after normal deletion. On interruption or failed checks, revert the snapshot instead of searching for files or issuing bulk deletions. Do not export activity dumps, gallery screenshots or system logs. Android itself may record synthetic URIs.

## What the result measures

- On creation each activity verifies three distinct test-only Owner UIDs, zero requested permissions, the same single current signing key, no signing history or shared UID, and the private sender provider. Arm requires the framework's shared initial caller identity and activity result target to match the donor. Two numeric IDs pass in memory without URI grants. Only one delivery can consume that session. Process loss invalidates it.
- The reader tests the two exact primary image rows and corresponding local picker URI shapes before starting the real sender, immediately before and after reading the copy and on return. It requires absent read and write grants, no persisted grants and an actual SecurityException for each fresh read. A missing file or unrelated failure is inconclusive. These probes never read original bytes, even on an unexpected successful open.
- The recipient checks the one exact canonical production copy URI, matching ClipData and stream, read-only temporary grant and no write grant. It checks the PNG chunks, CRCs, RGB dimensions, every composite pixel, absence of the synthetic comment and absence of trailing data. The donor verifies both original rows before the trial and after return. Before deletion it rechecks owner, name, folder, type, publication state and exact bounded bytes for each row. No collection query, unrestricted URI input, background service or persistent grant is involved.
- The chooser does not guarantee a visible caller package. This test relies on the isolated set of installations, the private authority and an actual live grant. A positive result describes the **recipient's** access to these fixtures. It cannot attest the sender's entire grant set, prove the system chooser appeared without operator observation, or establish behavior of other apps. It makes no claim that a recipient cannot retain a copy.
