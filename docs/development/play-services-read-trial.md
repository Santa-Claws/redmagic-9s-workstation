# Testing the SDK 36 configuration reader across two Android processes

On a RedMagic 9S Pro running LineageOS 23.2, the first valid request failed before the receiver decoded it. The handset delivered flags `0x12` even though the Java caller sent zero. Host-only Binder tests had missed this.

[Android native Binder](https://android.googlesource.com/platform/frameworks/native/+/refs/heads/main/libs/binder/IPCThreadState.cpp) adds the transport flag for accepting reply descriptors (`0x10`). [BinderProxy](https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/core/java/android/os/BinderProxy.java) can also collect noted AppOps (`0x02`). The matching frozen Android 16 sources place these operations at IPCThreadState.cpp line 927 and BinderProxy.java lines 594–595. The local header and IBinder.java define the numeric values.

The [receiver](../../scripts/play-merge/services-sdk/Request.java) now allows zero, `0x10` and `0x12` only. It still rejects one-way calls, unexpected flags, an actual incoming file descriptor and oversized requests. The [reader](../../scripts/play-merge/services-sdk/BoundRead.java) checks the transaction result and the entire response shape, including descriptor presence. The transport bits grant no caller authority.

## What ran

Two fresh, independently signed SDK 36 apps used separate ordinary UIDs. Both had backup disabled and no network, storage or account permission. The activities required Android's DUMP permission to launch. Neither app requested DUMP. A signature or known signer permission protected the service, with additional checks of package ownership and signing history. The service never retained the temporary Binder token. The trial used one sample value and a fresh package namespace. It contained no Google code, production keys or real configuration.

The test builds the same generated method numbers and wire descriptor as the [disabled SDK review](play-services-sdk.md). It substitutes test identities and a sample decoder. The reader runs on a worker thread, rejects reuse and checks the peer again. The host verifies both installed base APK hashes and checks the two UIDs' individual test tags for each call.

| Action | Observed receiver calls | Observed decision |
| --- | --- | --- |
| PASS | connect, getConfig | Accept |
| EXTRA | connect, getConfig | Reject trailing data |
| SHORT | connect, getConfig | Reject header without a word |
| STALE | connect, getConfig | Reject changed word |
| FAIL | connect, getConfig | Reject remote exception |
| FD | connect, getConfig, descriptor added | Reject descriptor-bearing oversized reply |
| WRONG | None of the two calls | Reject wrong interface |
| UNKNOWN | connect, getConfig | Reject unsuccessful transaction |
| FIRST | connect only | Reject first changed word before the second operation |

All nine cases passed in one continuous run. An earlier wrong-interface fixture was invalid because the generated stub returned its constant on INTERFACE_TRANSACTION. The corrected fixture writes the deliberately different descriptor on that transaction and the client verifies it saw the mismatch. The descriptor-bearing reply is also oversized, so this case does not distinguish between those two checks. Only `0x12` was directly measured on the device. The host checks the whole low byte and selected high bits.

Both apps and their temporary permission were confirmed absent after cleanup. SELinux remained enforcing. This demonstrates the private exchange with synthetic identities. Play services, the Play Store, Android framework changes and real installer prompts remain untested here.

## Reproduce

Use the same [1011 bundle](play-services-bundle.md) and Android 16 frozen inputs. Prepare an empty private parent outside the source trees. Run from the project root.

```sh
umask 077
python3 -IBu scripts/play-merge/services-read-trial/build.py \
    "$FROZEN" "$STOCK_OUT" "$BUNDLE/1011" "$PRIVATE/new-pair"
```

The builder checks the signed manifests after normalizing the one disposable public certificate, runs twelve manifest mutation checks across the pair, checks API references and records the APK hashes. The keys are removed with the temporary build directory. Keep the pair together.

For an authorized test, select one API 36 device with just Owner unlocked. Check both package names and the permission are unused before installing the pair. Verify the two installed APK digests against the fresh manifest. Explicitly open `org.redmagicworkstation.replytrial.receiver/.Prime` once. Launch `org.redmagicworkstation.replytrial.client/.Run` with each table action individually. Start at Home each time, capture only the trial UIDs' REPLY_TRIAL and REPLY_PEER records since that launch, and stop on any mismatch. A timeout or generic failure cannot count as a denial. Remove only the APKs matching this build and confirm both packages and the custom permission are gone.
