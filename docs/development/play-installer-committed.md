# Observing the Store after package publication

**Store 85312740 remains ineligible to request installs.** On seven verified historical APKs, the host reproduced both the stock denial and the exception for a missing declaration. The exact signer and split inventory matched even when the files had different names. The base targets SDK 37 and requests privileged `INSTALL_PACKAGES`. Neither it nor the reviewed splits declare ordinary `REQUEST_INSTALL_PACKAGES`. Even simulated source approval cannot supply that declaration.

## Reproduce offline

Run from the repository root with the frozen Lineage checkout including its JDK 21. The second run also needs the [previously authenticated private catalog](play-installer-identity.md), Python 3.11+ with cryptography, trusted host aapt2 and apksigner binaries, and their trusted apksigner.jar with apksig classes. Use a trusted temporary filesystem with space for a private copy of the seven APKs, about 69 MiB. Normal exit removes the temporary files.

```sh
python3 -IB scripts/play-merge/installer-committed/test.py "$FROZEN"
python3 -IB scripts/play-merge/installer-committed/test.py "$FROZEN" \
  --catalog "$PRIVATE_CATALOG" --tools "$HOST_BIN" --jar "$APKSIGNER_JAR"
```

The [fixture](../../scripts/play-merge/installer-committed/test.py) pins eight Android files and the shared host doubles. It builds a disposable Java source file with original methods and a second, more restrictive copy of one method, then runs the host JDK with a 128 MiB heap. No APK code runs. No product files, permissions, AppOps or sessions change. The preview has no dependency on this experiment.

| Input | Observed result |
|---|---|
| Synthetic package with ordinary request, fabricated signer and one-byte files | 42 checks passed. The positive result means only that an ordinary fresh confirmation would be required. |
| Authenticated historical English ARM64 release | 18 checks passed. Identity matched. The original and restricted decision both blocked the Store at the declaration check. |

## What this tests

All source paths below are relative to `frameworks/base`.

* The historical mode reuses the [identity verifier](play-installer-identity.md) to authenticate the pinned signed index, version, target, manifest evidence, signer, sizes, split names and hashes. The host copies and rehashes the files into a new temporary directory. Java independently verifies each copy with ApkVerifier at API 36, requiring v3, successful source stamp verification, one current certificate and the reviewed two-certificate history. Stamp verification alone cannot identify a trusted publisher.
* The frozen `core/java/com/android/internal/pm/parsing/pkg/PackageImpl.java` methods expose version, package name, target, requested permission keys, signing details and the actual split list construction at lines 815–859. The fixture models publication using these methods over simulated fields. The authenticated run fills the signing fields with actual DER bytes. The extracted `core/java/android/content/pm/SigningDetails.java` and `Signature.java` accessors expose those bytes for comparison. Android's null base name maps to the empty inventory key. The gate checks each manifest split ID against the hash of its corresponding code path. Swapped paths, duplicate IDs, a missing split, stale generations and unexpected signing history fail observation.
* In `services/core/java/com/android/server/pm/ComputerEngine.java` lines 3937–3989, the disposable change adds only a final conjunction to `canRequestPackageInstalls`. Existing caller ownership, instant-app, target, declaration, source policy and restriction checks run first. The Store additionally needs Owner, an exact caller UID, present policy, a matching published package, current generation and matching evidence. The synthetic run exercises vetoes after stock approval, including changed and missing bytes. The authenticated run exercises the observer independently because the declaration already fails.
* `pm/pkg/mutate/PackageStateMutator.java` lines 88–113 compare package and global state sequences. The fixture explicitly rejects a null initial state, which that helper otherwise treats as success. The test renews synthetic generations between independent cases. Never renew real evidence without a fresh verification.
* The extracted `AppOpsService.getPackageTrustedToInstallApps` and `PackageInstallerSession.computeUserActionRequirement` exercise simulated source policy and user-action decisions. Only an explicit fresh ordinary prompt is accepted as a prompt candidate. The model excludes preapproval, prior acceptance and nonzero flags. Android adds internal flags, so this predicate only applies to the test. No test records consent.

## Limits and decision

The donor `services/core/java/com/android/server/pm/ext/PlayStoreHooks.java` in overlay5 adds both install and delete requests during parsing and inherits other behavior. Its registry returns the default parser in this preview. [Parsing precedes certificate collection](play-installer-request.md). Keep the donor hook off. The separate PackageInstaller declaration and attribution checks still apply. A query veto cannot enforce all session paths or enable a missing declaration.

This is a single-threaded host observation. The fixture supplies package state, publication, Owner membership, opt-in, UID, AppOps, user restrictions and a projection of the two relevant install permission names. It does not read a live PackageManager snapshot. Its temporary file names and synchronous hashing are unsuitable for system-server locks. A future observer would need immutable file handles and off-lock verification, followed by synchronized revalidation of package generation, user state, source, caller, session ownership and revocation. Reboot, replacement, user changes and cancellation must invalidate outstanding evidence. See [lifecycle](play-installer-lifecycle.md) and [confirmation boundaries](play-prompts.md).

The clean direct path still needs a publisher-signed release declaring the ordinary request and a fresh [version and compatibility review](play-update-policy.md). No such release was established here.
