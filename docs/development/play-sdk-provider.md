# Android 16 companion provider trial

The RedMagic passed the disposable pair on first launch and after a cold restart of the test apps. This tests the Android transport and the shape of calls made by the reviewed framework. No Google package, privileged companion, account or real bridge participated.

## Reproduce the host check

Use the frozen Android tree and the [revision 7](play-standalone.md) overlay. The runner uses their pinned Java 21, public Android 36 SDK, D8, aapt2 and zipalign inputs. Run from the repository root.

```sh
python3 -IB scripts/play-merge/sdk-provider/build.py "$FROZEN" "$BUILD/overlay/tree"
```

The runner checks the exact source of `GmsCompatApp` and `GmsCompatTrust`, including the disabled factory pin, system-image requirement, method numbers, key and authority. It checks three DEX files, their compiled manifest dumps and four rejected mutations per variant. Use `--out` with a fresh private path outside this checkout to keep the two unsigned test APKs.

## Boundaries

* The standalone [provider](../../scripts/play-merge/sdk-provider/RpcProvider.java) checks the authority, exact method string and absence of both argument and extras before any caller lookup. Android supplies the calling package. The [identity check](play-sdk-identity.md) runs inside the Binder transaction. No provider initialization work, storage, network or permission grants are necessary.
* Method `0` requires a role that is always denied. Method `1` authenticates an ordinary caller. With the actual companion name, its [receipt](../../scripts/play-merge/sdk-provider/Receipt.java) always refuses to return a handle. The build never packages that provider DEX into an APK.
* Only the disposable receiver uses a [different receipt](../../scripts/play-merge/sdk-provider/trial/Receipt.java). It checks the exact test names and equal signing identities. Each success returns a new empty Binder. This object offers no application interface. Each test package declares only its peer in package queries. Both have separate UIDs and request no permissions.

## On-device result

The two synthetic apps shared a disposable signer. The client checked the exported provider's identity, flags and signer before calling it. Each of the two runs returned `PROVIDER_TRIAL PASS`.

| Check per run | Observed |
| --- | --- |
| Ordinary request by authority and by URI | Two distinct remote handles answered ping with empty descriptors |
| Role request | Rejected with the expected role error |
| Wrong method spelling, number or encoding | All 16 rejected |
| Arguments or extras, including empty values | All eight rejected |
| Cleanup after both runs | Both test packages removed, SELinux enforcing |

A matching pair cannot establish rejection of a mismatched signer on the device. Direct Boot behavior, factory identity, activation, authenticated policy delivery and the full [protocol](play-sdk-core.md) remain untested here. Do not ship the test receipt or replace a privileged service with this trial.

The [two-UID protocol test](../../scripts/play-merge/sdk-protocol-trial/) passed on Android 16 at first launch and after stopping both processes. It exercised the restricted client's real synchronous Binder methods. The Play role stayed disabled.
