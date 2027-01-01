# Android 16 public SDK services for the Owner experiment

**Disabled host experiment.** [The builder](../../scripts/play-merge/services-sdk/build.py) produces two independent public SDK 36 DEX files in temporary storage. It builds an unsigned, disabled APK from the receiver only. The APK has no permissions, provider, activity or assets. Both service declarations are disabled and unexported. The build has no signing, installation or activation step.

## What this tests

The [old code 14 mismatch](play-services-parcels.md) can silently invoke the wrong operation. This experiment pins both 1011 AIDL inputs, checks each upstream method position and generates private descriptors from the upstream digest, v179 configuration digest and exact reduced interface. A schema change requires a matching caller and service update. These descriptors carry no proof of caller identity.

| Interface | Binder code | Review behavior |
| --- | --- | --- |
| Main | 1 | Check the caller before decoding, validate the package and primary process claims and require a live lifetime token. Never retain the token. |
| Main | 14 | Require a matching interface and an empty argument list. SDK 36 omits the trailing-data check on the generated zero-argument method, so this receiver does it explicitly. |
| Client | 1 | Reject definition requests. No redirection, service registration or callbacks. |

Only interface queries bypass the request checks. Service requests must be synchronous, at position zero, at most 4 KiB, free of file descriptors and have a reply. A client-provided process name and token prove neither OS process identity nor process lifetime. Main calls would each reread the signed configuration and recheck caller identity around delivery. They have no connection state or session authorization.

The historical [identity gate](play-sdk-inert-current.md) still disables all Play roles. Its version limits and the projected ceilings cannot authorize the newer catalog. The host success cases compile against a separate test-only identity and snapshot implementation. Neither double enters the APK. The real Google binaries and the original GrapheneOS endpoints cannot speak this private protocol. No Google Play functionality has been enabled.

The [two-app device trial](play-services-read-trial.md) found that a real Android 16 transaction could reach the receiver with flags `0x12`. The request check now accepts the two reviewed native transport combinations and zero. All nine cases subsequently passed on the phone.

## Reproduce

Use a retained [joint SDK work directory](play-sdk-joint.md), [1011 input tree](play-services-bundle.md), revision 7 host build, verified catalog and config cache, and [offline Android 16 host dependencies](../../scripts/android-lab/). Prepare a private scratch directory outside the inputs and checkout.

```sh
umask 077
python3 -IBu scripts/play-merge/services-sdk/build.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT/work" "$BUNDLE/1011" "$BUILD" \
  "$HOST_DEPS" "$CATALOG" "$CACHE" "$SCRATCH"
```

Two fresh builds matched unsigned APK SHA-256 `fada55dca0cc620a0e617fd49ca20b2449e51ca18bd098a1e668e5cb834ba44e`. D8 and TraceReferences ran on both sides using the public SDK. Receiver and caller contain 22 and eight DEX classes respectively. The builder checks the decoded manifest, DEX digests, reviewed descriptors and guard references. The delivery replay rejected 83 invalid inputs. The v179 decoder rejected all 64 single-bit changes, zero and the old v170 projection.

Four Android 16 host tests exercised the closed receiver, two generated proxies, unknown callers and request limits. Five more exercised successful Binder round trips under doubles, invalid claims, lost authorization, failed snapshots, wrong descriptors and trailing data on both codes. These tests run in Robolectric. They do not establish kernel Binder behavior, actual descriptor transfer, remote UID checks, service binding or working Play on a phone.

## Caller checks

The [review client](../../scripts/play-merge/services-sdk/BoundRead.java) requires an already verified service binding and a local generation check. Call it once on a worker thread. The binding owner must invalidate the generation and close the reader on disconnection or package or config changes. The reader accepts only the primary process names in this experiment. It never stores a returned configuration or uses a reply to grant access.

The generated SDK 36 proxy records the Boolean returned by `transact` and then reads the reply without branching on it. This reader uses the generated ordinals and requires a successful transaction and exactly 12 bytes, with no file descriptors. It accepts only a zero exception header followed by the recognized v179 word. An unexpected extra header, including additional framework metadata on an otherwise legitimate response, fails closed. Binder death, explicit cancellation and local generation checks can discard a result. They cannot recall a transaction in progress or guarantee the package will stay installed after a check. A blocked synchronous transaction still needs a separate lifecycle deadline.

Run `scripts/play-merge/services-sdk/verify_read.py` in place of `build.py` with the same arguments. The standalone caller compiled against public SDK 36 and passed TraceReferences. Two builds matched the same 16-class verifier DEX. Six Android 16 host tests covered both roles with test doubles, 128 bad single-bit values, ten malformed or unsupported responses, six mid-call changes, calls on the main thread, reuse after failure or success and concurrent cancellation. The caller has no activation path.
