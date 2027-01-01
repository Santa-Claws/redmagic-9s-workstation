# Ordinary client discovery on Android 16

**Host check only.** [OrdinaryDiscovery](../../scripts/play-merge/sdk-discovery/OrdinaryDiscovery.java) explores how an ordinary cooperating Owner app could find the companion. Its only entry compiles to constant false. No companion signer is enrolled. No manifest, package visibility, Android code or installed app changes.

A [separate compiled pair](play-sdk-client-pair.md) now versions the reduced protocol. The original discovery experiment here retains the unversioned contract as a negative control.

## What Lineage allows

On the frozen tree, `frameworks/base/services/core/java/com/android/server/pm/AppsFilterImpl.java` around lines 609–620 handles the companion's `forceQueryable` flag. An ordinary independently signed package gets no blanket visibility from this attribute. System packages, microG signing, system signing and explicit overrides are separate cases. The companion's own `QUERY_ALL_PACKAGES` works in the other direction.

For a cooperating client, a scoped manifest query for package `app.grapheneos.gmscompat` or exported authority `app.grapheneos.gmscompat.RpcProvider` matches the respective predicates in `AppsFilterUtils.java`. The runner compiles the actual package predicate, provider predicate and force-queryable expression with synthetic package records. It tests both positive and negative matches. This covers three decisions only. In particular `ComputerEngine.resolveContentProvider` around lines 4798–4854 still checks provider state and visibility. An unrelated third-party APK without a visibility path can get no result. No automatic visibility for arbitrary clients is established.

## How far the client gets

* The disabled branch type-checks the SDK 36 package and provider lookup, acquisition of an unstable provider client and method `"1"` with null arguments. It checks the Owner UID, independent ordinary peer UID, unique package, version 1009, single current signer without rotation, monolithic package, enabled components, process, authority and matching code paths. The signer digest must eventually come from an independently approved release. Rechecking the UID and metadata reduces exposure to replacement races but cannot bind an arbitrary returned Binder to its originating UID.
* The pinned revision 7 companion's `RpcProvider.kt` returns key `binder` after `Role.kt` checks Android's calling package against the enabled app and singleton UID. That check alone does not enroll a trusted caller. Method `"0"` separately requires a Play role. This client never requests it. Method 1 has no startup config transfer. The [v179 startup test](play-sdk-startup-link.md) uses its own synthetic endpoints.
* A live-looking handle and matching descriptor permit proxy construction only. Revision 7's first ordinary transaction returns a nullable BinderDef from `maybeGetBinderDef`. The reduced SDK contract returns an integer from `noteBinderUse` under the **same descriptor**. The check pins both signatures and verifies that the adapter uses only `asBinder` on that interface. Do not infer transaction compatibility from discovery. A real deployment would require a matched, independently verified protocol and peer, lifecycle handling, and separate client authorization. The [standalone provider](play-sdk-provider.md) still refuses a production receipt.

## Reproduce

Use the frozen tree, its stock output, the joint SDK work directory containing `work/contracts`, the revision 7 host directory containing `overlay/tree`, and an empty private scratch directory outside those inputs and the checkout.

```sh
python3 -IB scripts/play-merge/sdk-discovery/run.py "$FROZEN" "$OUT" "$JOINT" "$HOST" "$SCRATCH"
```

The run regenerates the v179 contracts, compiles against public SDK 36, checks bytecode, runs D8 and TraceReferences, then runs synthetic metadata and mock Binder tests against the stock host framework classes with a test clock. Identity refusals include wrong signer, multiple signers, rotation, shared UID, secondary user, package version, provider identity and disabled app. Dead, unreachable and wrong-descriptor handles fail. No PackageManager service, provider IPC, kernel Binder transport, APK, accounts or Google binaries participate.
