# Reduced ordinary client discovery trial

The [pair builder](../../scripts/play-merge/sdk-client-pair/build.py) exercises a narrow part of [discovery](play-sdk-discovery.md) with two cooperating SDK 36 apps. It imports the [versioned client compiler](../../scripts/play-merge/sdk-client-contract/contract.py) for both sides and reuses the startup fixture's installed-UID checks, certificate history checks and disposable signing helpers. The client has a rotated test key. The receiver has an independent key. Each package requests visibility of exactly one peer and no permissions.

## Host build

Use an existing joint SDK directory containing `work/contracts`. Choose a fresh output under a private directory outside both inputs and checkout. Each build creates new identities. Keep APKs from a single run together.

```sh
python3 -IB scripts/play-merge/sdk-client-pair/build.py "$FROZEN" "$OUT" "$JOINT" "$PAIR"
(cd "$PAIR" && sha256sum -c SHA256SUMS)
```

The host build passed contract comparisons, public SDK compilation, D8 and reference checks, DEX marker checks, compiled manifest shape checks and signature verification. There are three DEX payloads. The two wrong-identity variants reuse the respective aligned APK bytes with different signing material. Only the five signed APKs and checksum list remain in the output. The host test cannot establish package visibility or successful Binder delivery on Android.

## Device protocol

Use an unlocked, dedicated Owner test session on API 36. Confirm neither synthetic package already exists before beginning. For each row use only the indicated fixture files. Stop the client before each launch. Switching signing identities requires uninstalling only that disposable package. The legacy and matched receivers have the same test identity and version. Remove both trial packages when done.

* Client package `org.redmagicworkstation.clientpair.client`
* Receiver package `org.redmagicworkstation.clientpair.receiver`
* Activity `org.redmagicworkstation.clientpair.client/.Run`

Observe only fresh log lines tagged `CLIENT_PAIR` or `PAIR_ENDPOINT` in the trial processes. Each launch does one lookup sequence in a worker, reports one fixed status and finishes. A timeout, missing expected status, unexpected endpoint line or `FAIL` is a failed trial. Do not rely on old logs between launches.

| Client APK | Receiver APK | Expected CLIENT_PAIR | Expected PAIR_ENDPOINT |
| --- | --- | --- | --- |
| client | absent | UNRESOLVED | none |
| client | legacy | LEGACY_REFUSED | none |
| client | receiver | MATCHED_ZERO | NOTE_ACCEPTED once |
| client | foreignreceiver | RECEIVER_REFUSED | none |
| foreignclient | receiver | CLIENT_REFUSED | none |

`UNRESOLVED` only establishes that the authority did not resolve. The client checks installed identity before acquiring the provider, requests method `"1"` with null arguments, checks the single remote handle and compares the descriptor before creating a typed proxy. The legacy fixture models the old descriptor alone. Any attempted application transaction there emits `UNEXPECTED_LEGACY_METHOD` and fails. The matched fixture rechecks the caller UID, installed package and signer history at invocation, accepts exactly the synthetic arguments and returns zero. The other client operations are denied.

The fixture does not use a real companion, role, Google package, network, holder, account or framework hook. Zero is a fixed synthetic response. Descriptor matching provides protocol discrimination only. The peer checks and controlled build inputs supply the identity assumptions. No app visibility is established for unrelated third-party clients.

## Android 16 device result

On LineageOS 23.2 with one unlocked Owner, six cold client launches produced the exact outcomes below. The server and client used distinct ordinary application UIDs. The host verified the checksum list, repeated the check at the USB host and compared each installed base to the selected APK. A narrow read of the two trial UIDs' result tags after each launch counted accepted requests and unexpected legacy calls.

| Receiver | Client | Client result | Accepted calls |
| --- | --- | --- | --- |
| Absent | Expected | UNRESOLVED | 0 |
| Legacy descriptor | Expected | LEGACY_REFUSED | 0 |
| Reduced V1, updated in place | Expected | MATCHED_ZERO | 1 |
| Different signer | Expected | RECEIVER_REFUSED | 0 |
| Reduced V1 | Different signer | CLIENT_REFUSED | 0 |
| Reduced V1 | Expected, reinstalled | MATCHED_ZERO | 1 |

The legacy endpoint logged no unexpected method. Both trial packages and their transfer directory were removed. SELinux stayed enforcing. These apps have explicit mutual visibility and synthetic signing pins. No real Play caller or provider was present. See the [host protocol regression](../../scripts/play-merge/sdk-client-contract/) for deliberate cross-version calls in both directions.
