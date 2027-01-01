# Framework trust for the Play compatibility pair

This host-only source transform addresses code loaded into application processes and Binder handles obtained through the companion's RPC provider. The default policy disables these paths. The public tree contains no signing identity, release pins or test key. No signer generation, installation, runtime security setting or flashable artifact is part of this step.

## Integration

Apply `scripts/play-merge/trust.py` after `owner.py` on a disposable copy. It verifies input SHA-256 values for the four files it changes plus the frozen credential implementation, and preserves unrelated map entries. The CLI always selects disabled mode.

```sh
python3 -I -B scripts/play-merge/trust-tests.py "$FROZEN" "$OUT" "$POST_OWNER_REVIEW"
python3 -I -B scripts/play-merge/trust.py "$FROZEN" "$POST_OWNER_REVIEW"
```

The Python interface returns a new in-memory map. Calling `trust.transform(frozen, before)` embeds null sentinels and refuses supplied pins. A future private caller must explicitly select `profile="factory"` or `profile="test"` and pass a `pins` dictionary with exactly `library` and `companion` entries. Each value is 64 lowercase hex characters encoding SHA-256 of one current APK signing certificate in DER form. Missing, matching, single-character repeated and malformed values fail the build. Both profiles enforce the same runtime rules. Test mode grants no trust to user-installed or debug packages.

A private build pipeline should maintain two independently reviewed manifests with distinct dedicated identities across both roles and both environments. Select one manifest per build, reject cross-environment reuse, and independently compare each intended APK’s current certificate to the approved value before packaging. The function checks distinct digests within the supplied pair only. It cannot establish provenance, possession of separate keys or separation from another build. Do not derive expected trust from the candidate APKs, the device, runtime properties or a public placeholder. Historical lineage signers and multi-signer packages are excluded. Rotation requires coordinated framework pins and factory images.

## Runtime behavior

- `GmsCompat.maybeEnable` checks the pair before setting process roles or installing compatibility hooks in managed and client processes. Missing, hidden, disabled or mismatched packages leave startup hooks inactive. Ordinary applications without a managed role or client flag avoid these lookups.
- `GmsCompatLib.isTrusted(Context)` requires the Owner user, factory system packages with enabled application identities and distinct app UIDs, no shared user declaration, one exact current signer per package and the expected enabled, exported, direct-boot-aware `app.grapheneos.gmscompat.RpcProvider`. The provider’s authority, class, package, UID, version and code paths must match. The gate uses direct framework package-manager calls and rejects nested checks. The library accessor used by BinderProxy performs no trust lookups.
- Library loading rechecks the approved factory pair immediately before creating the package context and compares the returned library identity and fresh package state before the explicit class load. Updated system packages are rejected for both roles.
- Companion calls verify trust before the provider request and before registering a returned Binder. Both cached accessor paths recheck trust. A failed late check can raise a security exception. Existing handle death behavior may terminate a dependent process.
- Restoring frozen `CredentialOption.java` preserves a caller's explicit system-provider requirement. The donor override relaxed it for Google ID and could invoke a client RPC independently of runtime eligibility. Google sign-in using that request may consequently be unavailable.

## Limits and verification

Package checks, context creation and provider acquisition are separate operations. Concurrent replacement can still race a lookup. A check cannot unload executed code or retract Binder references already retained by callers. Restart dependent processes after revocation or image changes. Test package visibility, direct boot, dependency disappearance, same-user provider resolution, lookup overhead and reentrant callbacks on a disposable target before deployment. A disabled process hook does not disable independent server-side package policy or attest the boot chain. This gate alone cannot qualify a release.

The host tests compiled the transformed library against local Lineage framework APIs for all three profiles. They ran the injected Java predicate with synthetic byte strings and JVM doubles, checked failure on malformed profiles and altered inputs, checked source ordering and confirmed the exact credential restoration. Cases include absent packages, unavailable package manager, recursion, wrong or multiple signers, updated and disabled packages, shared or wrong-user UIDs and provider mismatches. The doubles do not exercise actual Android signatures, installs, package visibility, Binder IPC, boot or credential behavior. A complete staged framework compile remains a separate integration check.
