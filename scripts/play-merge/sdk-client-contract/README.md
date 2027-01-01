# Reduced client protocol check

The [discovery audit](../../../docs/development/play-sdk-discovery.md) found two different return types under a shared descriptor. The [compiler](contract.py) versions the ordinary reduced client descriptor on both ends, using the digest of the reviewed platform AIDL input. The startup role is separate.

Run from the repository root with the frozen Lineage tree and build output, the joint SDK directory containing `work/contracts`, the verified [Android 16 host cache](../../android-lab/README.md) and a separate private scratch directory. The test needs no device or network.

```sh
python3 -IB scripts/play-merge/sdk-client-contract/test.py "$FROZEN" "$OUT" "$JOINT" "$HOST_DEPS" "$SCRATCH"
```

The compiler compares generated platform, public caller and app sources against the prior build. Six altered, already versioned or swapped AIDL inputs and twelve generated source mutations must be refused. The runner then compiles the newly generated SDK caller and receiver and the reviewed [discovery predicate](../sdk-discovery/OrdinaryDiscovery.java). For coexistence in one JVM it also relocates the baseline Java types to test packages, preserving their old wire descriptor.

Four Robolectric tests exercise generated proxies and stubs on API 36.

* The matched proxy sends exactly one synchronous first transaction with the expected synthetic arguments and gets zero back.
* The discovery predicate rejects old, unknown, local, dead and absent handles before sending any application transaction. The disabled entry still returns false.
* A baseline proxy calling the versioned stub directly receives a SecurityException before the endpoint method runs.
* The versioned proxy also fails at the baseline stub. Discovery rejects this same endpoint without attempting the call.

The baseline here is the earlier reduced protocol with the legacy descriptor. It does not implement the original donor's BinderDef return. A host adapter supplies descriptor and liveness metadata, hides the local interface and resets Parcel positions around generated dispatch. Robolectric substitutes Android native operations. These tests do not exercise kernel transport, package identity, provider acquisition or Google behavior. See the [device fixture](../../../docs/development/play-sdk-client-pair.md) for the separate two-UID test.
