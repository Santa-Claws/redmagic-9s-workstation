# Owner caller checks at the 1011 receiver

**Host review only.** [generate.py](../../scripts/play-merge/services-caller-peer/generate.py) returns two Java sources in memory. `source()` extracts the installed-package checks from the pinned [OwnerCaller](play-services-owner.md). `guarded()` composes them into a temporary [GmsCompatService](play-services-sdk.md). Both reviewed operations retain the disabled `SdkIdentity.requireRole` check first. It rejects both candidate versions. The new checks remain unreachable through the closed receiver. The manifest still disables the app and both unexported services.

Use `CallerPeer.capture(owner)` synchronously inside the original Binder call. It reads `Binder.getCallingUidOrThrow()`, checks distinct ordinary user-0 application UIDs and derives the caller package from PackageManager. It checks the UID again after lookup. The receiver's own trusted context supplies PackageManager. A missing transaction throws, and a cleared identity maps to the receiver itself and fails. Never clear identity, move to another thread or cache a peer. `checkClaim(packageName)` requires exact agreement with the resolved name. A supplied process string never identifies a caller. The composed source also captures immediately before the snapshot read and calls `recheck(owner)` before returning the value. Discard the read on any error.

The reviewed installed state requires Core 264032035 or Store 85354840, exact current signer and ordered certificate lineage, matching split names and internal code paths, normal enabled code flags, and a sole visible UID association. The comparison also covers install and update times. Frozen Android 16 `ComputerEngine.getNameForUid` returns a shared name with a numeric suffix or no result for a shared UID. Require an exact package name and a null shared ID even when visibility filters show a singleton. Missing visibility fails closed. Review this behavior on any other OS.

The SDK cannot attest the remote process name, loaded APK bytes, actual process ABI, private privileged flags, effective capabilities or release eligibility. The declared default process in PackageManager is metadata. Another process under the same UID can make the same claim. Public flags exclude system and updated system packages. PackageManager lookups can race or return cached data. Even matching snapshots cannot prove one uninterrupted installation or distinguish separate transactions on a reused thread. Independent platform enforcement and package lifecycle handling remain required.

## Replay

Provide a private working directory, the [SDK receiver sources](play-services-sdk.md) under a prior build's `receiver` directory and the same local inputs as the [caller replay](play-services-owner.md). The test uses the current pinned Request source from the checkout.

```sh
lab="$HOME/redmagic-workstation/.build-local/owner-lab"
work="$lab/companion-lab"
mkdir -m 700 -p "$work/services-caller-peer"
python3 -IB scripts/play-merge/services-caller-peer/test.py "$lab" \
    "$lab/../sources/lineage-23.2/out" "$work/protocol-trial/work/sdk-java-base/system" \
    "$RECEIVER" "$work/services-caller-peer"
```

The complete receiver compiled against public SDK 36. The historical December 21 catalog and all 19 APKs verified offline. **178 checks passed** using the compiled peer and original closed role gate, verified base certificate histories and synthetic Binder and package state. Cases include both older versions, incorrect claims, changed UID during lookup, a cleared identity, thread handoff, hidden shared identities, signer and split changes, and replacements. No APK code, Android service or kernel Binder transaction ran. These results establish no present release eligibility.
