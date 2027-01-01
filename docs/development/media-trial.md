# Owner Photo Picker trial

**Host validation passed. Android behavior is untested.** This experiment asks whether the existing Owner photo picker can deliver one unchanged synthetic PNG to an app without library access. Try this before changing [storage policy](play-storage.md). Neither app requests any permission. They use separate ordinary package identities with no shared UID.

## Host replay

From the project root, point `FROZEN` at the reviewed read-only Android source snapshot and `STOCK_OUT` at the matching stock Lineage out directory. No Android connection is needed.

```sh
python3 -IB scripts/privacy/media-trial/test.py "$FROZEN" "$STOCK_OUT"
```

The default replay discards all outputs. Add `--output "$PRIVATE_LAB/unsigned-media"` for a fresh directory outside the repository. Both APKs are unsigned and need alignment before any lab signing. The script uses the pinned SDK 36, JDK, AAPT2, D8 and R8. It checks compiled manifests and performs TraceReferences against the public SDK alone. No signing, installation, device commands or downloads are included.

The JVM decodes both embedded 64 × 64 PNGs and checks every pixel. It tests their SHA-256 pins, single-byte mutations at every offset, truncation, extension, oversized input, wrong selection, URI shape and cleanup metadata. The Android verifier reads at most 151 bytes and decodes no user-supplied bitmap. It requires the entire embedded byte sequence, exact PNG dimensions and digest. A provider that reformats even an equivalent image will fail the trial.

## Disposable emulator only

1. Use a fresh, offline Android 16 AOSP emulator with ranchu hardware, user 0, the system package `com.android.providers.media.module`, an empty gallery, no accounts, and no host file sharing or camera passthrough. Take a clean snapshot. Keep physical devices disconnected. Never try this on a personal gallery. The hardware and Owner checks are guardrails and cannot establish that the gallery is clean.
2. In an isolated emulator lab, align and sign the unsigned outputs with disposable test credentials and verify the signatures. Install both only on that emulator. Do not grant permissions. Stop if the picker or any unexpected app requests library access.
3. Open **Tiro Markers** (`org.redmagicworkstation.media.producer`). Tap **Create two synthetic markers** once. Wait for confirmation. Leave it via Home, keeping the task alive. It inserts only a green plus and an orange minus under Pictures/TiroTrial. It saves the returned row URIs only in activity memory.
4. Open **Tiro Pick** (`org.redmagicworkstation.media.consumer`). Tap **Pick the green plus or cancel**. If anything except the markers appears, cancel immediately and restore the snapshot. In separate fresh runs, test Back, the orange minus, and the green plus. Expect cancellation without opening an image, rejection, and a verified green plus, respectively. Record only the aggregate outcome. End the consumer task with Back.
5. Return via Recents to the original producer. **Remove verified pair** checks both rows before deletion, then rechecks each exact inserted URI, owner package, display name, folder, type, published state and bytes immediately before deleting that item. No gallery search or recovery by name occurs. If a row differs, the task was recreated, or anything fails, stop and restore the snapshot. Restore it after successful runs too. Checks and deletion are separate operations. A race or interrupted update can leave partial or pending markers. Uninstalling the apps alone can leave shared media behind.

## What this can establish

The single-selection activity resolves only the AOSP system picker. It accepts a local Owner picker URI with a read grant and no write or prefix grant. The legacy picker may duplicate the same URI in one clip item. A persistable grant may be offered by the OS, but the client never takes it. Temporary grants may remain valid until the receiving task ends. An incompatible provider, OEM package, cloud item, different user or alternate URI format causes a stop. Small synchronous provider operations can still stall if the emulator is unhealthy.

The orange selection intentionally grants the consumer temporary read access to that item. Its rejection exercises client validation. There is no test of access to an unselected item, grant revocation, selection-table enforcement, third-party app behavior or Storage Scopes. The consumer never guesses another row ID, scans media, shares a descriptor or stores image bytes. A successful emulator run would only establish a possible single-image workflow for this fixture.
