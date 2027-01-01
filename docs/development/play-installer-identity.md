# Verified Store identity across installer review

**Store 85312740 remains blocked as an ordinary installer.** All seven historical APKs passed offline integrity and signer checks. The base targets SDK 37. It asks for privileged `INSTALL_PACKAGES` and lacks ordinary `REQUEST_INSTALL_PACKAGES`. The selected splits also lack the ordinary request. A signature alone cannot supply it. Android’s per-source setting and a user choosing to review a package cannot supply it either.

The least invasive direct path requires an independently authenticated publisher build that declares the ordinary request. Re-evaluate the complete release and [compatibility caps](play-update-policy.md) before considering it. In the meantime, a user can independently choose a separate trusted ordinary distribution source for an app it publishes. That source must own its own user-initiated transaction, use Android’s own source approval and require fresh platform confirmation per install. A helper accepting Store sessions, APKs, intents or commands would change attribution. Do not add such a relay. No alternative tested here enables Play Store installs or updates of Core and Store.

The [consent replay](play-installer-consent.md) separates the Settings source switch from Android’s per-install decision. Even an allowed source needs a valid declaration.

## What changed

The [earlier lifecycle model](play-installer-lifecycle.md) relied on a test flag for fresh APK verification. This independent host fixture can instead verify the actual private historical release and feed its reviewed identity into an in-memory lifecycle test. It has **no approval output**. Missing evidence, new release information and the known missing request all stop the review.

Run from the repository root with the frozen Android checkout. The second command also needs the existing local [historical catalog](play-config.md), Python 3.11+ with cryptography, and trusted host aapt2 and apksigner in one directory.

```sh
python3 -IB scripts/play-merge/installer-identity/test.py "$FROZEN"
python3 -IB scripts/play-merge/installer-identity/test.py "$FROZEN" --catalog "$PRIVATE_CATALOG" --tools "$HOST_BIN"
```

The optional mode checks the pinned signed index and exact seven-file English ARM64 inventory, then privately snapshots about 69 MiB of authenticated bytes to avoid reading different APKs across tools. Use a trusted local temporary filesystem with space. The temporary directory is removed on normal exit. The [existing APK verifier](../../scripts/play-merge/play-apks.py) checks each APK's hash, signature at SDK 36, source stamp verification result, current signer, ordered history, package, version and split identity. AAPT2 permissions and manifest trees are separately checked for request absence. The Java fixture receives the reviewed name, version, signer history, map of manifest split name to SHA-256 and the relevant install permission projection. It treats the empty split key as the base independently of installed file paths. The first command uses synthetic content hashes and the same review constants. Neither mode executes APK code or fetches anything. A historical release passing integrity checks proves neither currency nor compatibility.

## Frozen source boundaries

Paths are relative to `frameworks/base`. The fixture extracts methods and classes from two SHA-256 pinned files into a temporary JDK 21 source launcher with a 96 MiB heap.

* `services/core/java/com/android/server/pm/pkg/mutate/PackageStateMutator.java` lines 52–54 and 88–113 track package and state sequence changes. The extracted `generateResult(null, ...)` returns success, so a missing generation must independently stop review. Use a fresh observation per install, replacement or boot. Require object continuity and consume on every attempt, including rejection. A reused UID, identical replacement bytes or reset counters after boot cannot prove identity continuity. The test deliberately invalidates on unrelated sequence changes too. See `PackageManagerService.java` lines 8122–8145 for the platform's lock and sequence check. The host never calls a package state mutation API.
* `packages/PackageInstaller/src/com/android/packageinstaller/InstallStart.java` lines 140–185 and 274–294 implement attribution and the UID-level permission request query. The extracted query returns true if another package under that UID asks for the permission. Reject shared or ambiguous identities first. Preserve the [stock installer decisions](play-installer-request.md), including the separate v2 checks, source AppOp, user restrictions, session ownership and Android confirmation. Unexpected declaration evidence requires a new release review.
* A future trusted observer would need a committed package snapshot from `services/core/java/com/android/server/pm/Computer.java` lines 199–211 and package state including shared UID and system status. Enumerate actual users and their effective states. `pkg/PackageStateInternal.java` lines 69–72 returns a default for absent entries, so sparse map keys cannot establish Owner exclusivity. `core/java/com/android/internal/pm/parsing/pkg/PackageImpl.java` lines 815–838 identifies the base with a null name and pairs split names with their code paths. Verify the actual committed files and signing details independently, then recheck generation, caller UID, unlock, user membership and revocation under the appropriate synchronization. Package counters alone do not track every external decision.

Both runs passed **74 host checks** covering ordinary declaration refusal, stale and missing observations, duplicate decisions, sequence changes, lifecycle invalidations, UID ambiguity, wrong identity, missing base, swapped split hashes and unexpected request evidence. Installed snapshots, package manager responses, caller IDs, user choices, publication events and post-verification state are simulated. This does not bind live installed bytes to system snapshots, validate concurrency, test UI or cancel real in-flight sessions. The separately [reviewed prompt requirements](play-prompts.md) and all existing preview restrictions remain unchanged.

The [committed package check](play-installer-committed.md) exercises the split and signer evidence on the same authenticated catalog. Its additional check can only reject an existing decision. It cannot grant permission.
