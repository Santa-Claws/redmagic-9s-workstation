# Owner Photo Picker trial

**Host validation passed. Android behavior is untested.** This experiment asks whether the existing Owner photo picker can deliver one unchanged synthetic PNG while direct reads of a second, unselected MediaStore image remain denied. Try this before changing [storage policy](play-storage.md). Neither app requests any permission. They use separate ordinary package identities with no shared UID.

## Host replay

From the project root, point `FROZEN` at the reviewed read-only Android source snapshot and `STOCK_OUT` at the matching stock Lineage out directory. No Android connection is needed.

```sh
python3 -IB scripts/privacy/media-trial/test.py "$FROZEN" "$STOCK_OUT"
```

The default replay discards all outputs. Add `--output "$PRIVATE_LAB/unsigned-media"` for a fresh directory outside the repository. Both APKs are unsigned and need alignment before any lab signing. The script uses the pinned SDK 36, JDK, AAPT2, D8 and R8. It checks compiled manifests and performs TraceReferences against the public SDK alone. No signing, installation, device commands or downloads are included.

The JVM decodes both embedded 64 × 64 PNGs and checks every pixel. It tests their SHA-256 pins, single-byte mutations at every offset, truncation, extension, oversized input, wrong selection, URI shape and cleanup metadata. The Android verifier reads at most 151 bytes and decodes no user-supplied bitmap. It requires the entire embedded byte sequence, exact PNG dimensions and digest. A provider that reformats even an equivalent image will fail the trial.

The JVM also exercises the control binding with mismatched identities, shared UIDs, malformed launches and invalid IDs. It checks open outcomes including explicit denial, successful open with immediate close, errors closing, missing rows, provider failure, null descriptors and pre-existing grants. The manifest and source checks flag changes in the launcher, grant surface and exact-row operations. Only a running Android system can validate Binder identities and actual MediaStore policy.

## Disposable emulator only

1. Use a fresh, offline Android 16 AOSP emulator with ranchu hardware, user 0, the system package `com.android.providers.media.module`, an empty gallery, no accounts and no host file sharing or camera passthrough. Take a clean snapshot. Keep physical devices disconnected. Never try this on a personal gallery. The hardware and Owner checks cannot establish that a gallery is clean.
2. In an isolated emulator lab, align both unsigned outputs and sign them with the **same fresh disposable key** used for these two apps alone. Verify both signatures. Install only on that emulator. Do not grant permissions. Stop if any app requests library access.
3. Launch **Tiro Markers** (`org.redmagicworkstation.media.producer`). Tap **Create two synthetic markers** once. This inserts only a green plus and an orange minus under Pictures/TiroTrial. Tap **Start isolated reader**. Only the producer has a launcher entry.
4. In **Tiro Pick** (`org.redmagicworkstation.media.consumer`), tap **Pick the green plus or cancel**. If anything except the two markers appears, cancel immediately and restore the snapshot. In separate fresh runs, test Back, the orange minus and the green plus. Back from the picker should report cancellation. Choosing orange should stop at the wrong-marker check. Only the green run can report **Green verified. Orange denied before and after.** Record only the aggregate outcome.
5. On return, **Remove verified pair** checks both rows before deletion, then rechecks each exact inserted URI, owner package, display name, folder, type, published state and bytes immediately before deleting that item. No gallery search or recovery by name occurs. If a row differs, the task was recreated, or anything fails, stop and restore the snapshot. Restore it after successful runs too. Checks and deletion are separate operations. A race or interrupted update can leave partial or pending markers. Uninstalling the apps alone can leave shared media behind.

## How the control works

The producer holds its insert URIs in activity memory and verifies both items immediately before launching the consumer and again on return. Both apps check matching signatures and separate UIDs. The producer shares its Android caller identity on one explicit activity launch. The consumer checks that identity against both the installed publisher and result recipient. It accepts one primitive extra, the exact orange row ID. No URI, clip or grant flags travel in that handoff. There is no general probe endpoint or row search.

Before opening the picker and again after successfully reading green through the picker URI, the consumer reconstructs the direct external-primary MediaStore image URI for that orange row. An existing grant stops the run. The consumer tries a read-only descriptor open and counts only an explicit plain SecurityException during open as denial. Any returned descriptor is an exposure even if closing fails. It is closed immediately without reading. Null descriptors, missing files, unexpected exceptions, stale identities and changed rows cannot pass. The consumer returns only a result code.

The system picker may duplicate a single URI in a legacy clip and may offer a persistable grant. The consumer accepts one local Owner URI with read access, rejects write or prefix grants and never persists access. Temporary grants may remain valid until the receiving task ends. Selecting orange explicitly grants access to that selection and tests client rejection only. Cancel does not exercise the second probe.

## Limits

Even a successful emulator run would cover one selected picker URI and one unselected direct MediaStore URI at two instants. It cannot establish the cause of a SecurityException, coverage of other URI aliases or filesystem paths, grant revocation, selected-library enforcement, third-party app behavior or Storage Scopes. Owner rechecks narrow the risk of a stale or replaced marker without making the operations atomic. Unexpected provider packages, URI formats and cloud items cause a stop. Small synchronous provider operations can stall on an unhealthy emulator. Neither client displays or stores selected media, descriptors or paths. The OS picker itself displays marker thumbnails.
