# Android 16 startup and configuration replacement

The [startup reader](play-sdk-startup.md) now runs across two real Android application processes. It reports one fixed configuration measurement. It cannot start Google software, set permissions, change policy, update packages or sign in. Both same-key and [independently signed test clients](#independent-signers) have run. The framework entry remains disabled.

## Rebuild

Use the seven inputs described for the [host run](play-sdk-startup.md). The last path below must be new, with an existing private parent outside the sources. The builder does not invoke ADB.

```sh
python3 -IB scripts/play-merge/sdk-foundation/trial.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT" "$BUILD" "$CATALOG" "$CACHE" "$PRIVATE/startup"
(cd "$PRIVATE/startup" && sha256sum -c SHA256SUMS)
```

Each build uses fresh disposable keys. Keep a trusted local digest of SHA256SUMS before transfer. Verify both the digest and the individual APKs on the receiving computer. Recheck the installed base APK for each step. The holder variants share one package name. Their contents are synthetic wrappers around the test configuration. They use separate keys from the client and endpoint. All seven APKs were verified by the SDK signer tool and checked against the expected file inventories. The four holder variants contain no code. The three apps request no Android platform permission. In the default build the receiver defines a private signature permission, which the two clients request. The independent mode uses no permission declaration. There are no boot receivers, root requests or network operations.

## Device results on 2027-01-01

**Working with limitations** on the unmodified Android 16 framework in the signed tiro build. The tests checked Owner, build, enforcing SELinux, unlocked Home and absence of all package names and the permission before installation. Do not replace existing apps or run these packages on a build that already supplies framework classes under the same names.

The [client](../../scripts/play-merge/sdk-foundation/fixture/Run.java) requires the expected provider, a different app UID, a matching signature and a remote Binder with the exact V2 descriptor. The [endpoint](../../scripts/play-merge/sdk-foundation/fixture/TrialEndpoint.java) allows only the ordinary connect transaction and rechecks the caller. The identity check uses the Binder UID and package metadata. A caller-supplied process name is only a label. The trial never calls the callback.

The client and receiver used the same signing key. The first client reported MISSING without the holder and PASS after it appeared. A second package signed with the same key acquired an endpoint, then received DENIED both under its own name and the expected client name. PASS repeated before and after stopping the receiver. The normal client also required rejection of null or incorrect names, a missing callback, the Core entry point, a configuration update request and a previous interface token.

The extended run kept **one Activity and the same Binder proxy** across seven steps. The first action was BEGIN. Subsequent actions went to that instance using singleTop. Each fresh result was read only from the corresponding client UID, log tag STARTUP_TRIAL and start time. Results contain no configuration text. The instance refuses reordered steps, restoration after process death, concurrent actions and a sequence longer than one minute.

| Action | Installed synthetic holder | Result |
|---|---|---|
| BEGIN | Reviewed v179 | Verified |
| CHANGED | Same signer, length and version, altered content | Rejected |
| RESTORED | Original v179 over the changed one | Verified |
| REMOVED | No holder | Missing |
| FOREIGN | Same content and version, different signer | Rejected |
| UPGRADE | Expected signer and content, unreviewed v180 | Rejected |
| RECOVERED | Original v179 | Verified |

The three signer or version transitions that needed a clean install used only the disposable holder. No downgrade override was used. All four package names were absent after each trial. The private transfer folder and temporary signing keys were removed. The phone returned to Home.

A previously verified measurement never replaced a fresh check on the next call. A caller can still keep old information after it is returned. This does not test immediate revocation in a long-lived consumer, dispatch under a Google UID, Android startup order or actual Play behavior. See the [separate replacement-during-read test](play-sdk-delivery-live.md).

## Independent signers

**Working with limitations on 2027-01-01.** Rebuild with `--cross-signer` and a new output directory. The [builder](../../scripts/play-merge/sdk-foundation/peer.py) extracts the installed-package and certificate checks from the hash-pinned SDK preview. It compiles fresh pins into the opposite peer. The receiver and client use separate disposable keys. No Google key, system role, general package visibility or shared permission is involved.

The receiver requires the exact package and verifies the [calling Binder UID](https://developer.android.com/reference/android/os/Binder#getCallingUidOrThrow()) at discovery and on both sides of each successful snapshot. The client checks the provider's authority, component, UID, version and signer before resolving the handle, again before using the returned bundle and around measurements. The UID must remain stable throughout the session. Both parties require one ordinary Owner package with no shared UID or splits, enabled, installed and outside system, debug, test, suspended, archived and instant states. Access to the trial data requires version 1. The checks use [Android's installed signing history](https://developer.android.com/reference/android/content/pm/SigningInfo#getSigningCertificateHistory()) in oldest-first order as well as its current signer.

The final run used APK Signature Scheme v3 throughout the two peer packages. The [signing tool](https://developer.android.com/tools/apksigner) inspected each rotated APK's two certificates after signing. Within each package the unsigned version-1 controls were identical before signing. There were 20 matching results, including all seven retained-handle steps above. In this mode the same-key wrong package was already refused at discovery.

| Peer installed for the next fresh RUN | Expected status observed |
|---|---|
| Client with unrelated key | CLIENT_REFUSED |
| Correct current client key without predecessor | CLIENT_REFUSED |
| Same current client key and a different valid predecessor | CLIENT_REFUSED |
| Correct two-key history, client version 2 | CLIENT_VERSION |
| Restored client | PASS |
| Receiver with unrelated key | RECEIVER_REFUSED |
| Correct receiver key, version 2 | RECEIVER_VERSION |
| Restored receiver | PASS |

The host changed one peer at a time, verifying the installed APK hash before removing each disposable package. A missing app, unexpected exception or failed setup cannot count as signer rejection. Use a clean install between controls. The untrusted receiver controls were rejected during provider inspection, before the client requested a handle.

The client remains a synthetic Activity, so it cannot establish behavior before application creation. Package-manager checks around a call do not atomically authenticate an arbitrary Binder object. The receiver discloses only a fixed public measurement and never invokes a callback. Additional work is required before accepting an authority that can exercise a privilege or deliver sensitive data. See the [disabled framework entry](play-sdk-entry.md).
