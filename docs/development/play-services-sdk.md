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

## Reproduce

Use a retained [joint SDK work directory](play-sdk-joint.md), [1011 input tree](play-services-bundle.md), revision 7 host build, verified catalog and config cache, and [offline Android 16 host dependencies](../../scripts/android-lab/). Prepare a private scratch directory outside the inputs and checkout.

```sh
umask 077
python3 -IBu scripts/play-merge/services-sdk/build.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT/work" "$BUNDLE/1011" "$BUILD" \
  "$HOST_DEPS" "$CATALOG" "$CACHE" "$SCRATCH"
```

Two fresh builds matched unsigned APK SHA-256 `8ff151492fc8e1f202f849792b99e665ca61591ef098f63fcbc1f801748c372c`. D8 and TraceReferences ran on both sides using the public SDK. Receiver and caller contain 22 and eight DEX classes respectively. The builder checks the decoded manifest, DEX digests, reviewed descriptors and guard references. The delivery replay rejected 83 invalid inputs. The v179 decoder rejected all 64 single-bit changes, zero and the old v170 projection.

Three Android 16 host tests exercised the closed receiver, two generated proxies, unknown callers and request limits. Five more exercised successful Binder round trips under doubles, invalid claims, lost authorization, failed snapshots, wrong descriptors and trailing data on both codes. These tests run in Robolectric. They do not establish kernel Binder behavior, actual descriptor transfer, remote UID checks, service binding or working Play on a phone.
