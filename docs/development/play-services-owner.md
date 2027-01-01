# Local Owner caller snapshot for the 1011 service experiment

[OwnerCaller](../../scripts/play-merge/services-owner/OwnerCaller.java) is a package-private API 36 comparison helper for an isolated framework experiment. It performs no binding, configuration changes or release decisions. The [two historical package sets remain blocked](play-owner-blockers.md).

Call `OwnerCaller::snapshot` from the caller side on a worker thread outside lifecycle locks. Pass the process's own framework context and expected primary process name. Compare results for equality only within that running process. On a mismatch or `SecurityException`, retire the read. Keep the digest in memory and discard it with the read. Independently invalidate on service death, package replacement, configuration or policy changes even if the digest matches. Never send the digest to a peer or rely on the client to authenticate itself.

## Scope

* Android 16 API 36, 64-bit process on an ARM64-first system, user 0 ordinary app UID. Require both public process names, context package and attribution package to match the primary Core or Store process. Legacy Core `.persistent` and the Store background process are out of scope.
* The [1011 split fixture](play-services-identity.md) pins Core 264032035 and Store 85354840, target 37, exact English split names, current signing certificate and ordered history. The older 1009 versions share signing histories and split names. The version check matters.
* Compare loaded and installed base and split paths with the fresh internal layout in frozen `PackageManagerServiceUtils.getNextCodePath`. Require enabled, installed, ordinary code packages. A launch snapshot can still have the stopped bit. Current installed state must have cleared it.
* Fresh Core declares a legacy shared ID. Android 16 clears the returned ID when the installed package has left the shared UID in `PackageInfoUtils.generateWithComponents`. Reject retained IDs, multiple or absent UID results, and any UID name mismatch. In frozen `ComputerEngine.getNameForUid`, a shared UID reports its shared name and numeric ID or no result. This catches a shared identity even when package visibility limits the peer list.

The digest covers the reviewed generation, UID, base path, installed version and install/update timestamps. Public SDK metadata cannot prove the mapped APK bytes, private flags, actual process ABI or freshness across package-manager caches and races. These checks complement the [system-side checks](play-services-identity.md). The service must independently authenticate its Binder caller.

## Offline replay

Use the frozen project checkout, its matching stock output, existing SDK Java base and the local signed catalog. Run from the repository root.

```sh
lab="$HOME/redmagic-workstation/.build-local/owner-lab"
work="$lab/companion-lab"
mkdir -m 700 -p "$work/services-owner"
python3 -IB scripts/play-merge/services-owner/test.py "$lab" \
    "$lab/../sources/lineage-23.2/out" \
    "$work/protocol-trial/work/sdk-java-base/system" "$work/services-owner"
```

The replay verifies the December 21 catalog at its historical floor and checks all 19 APKs in place using the existing verifier and split planner. It compiles against the public SDK and runs that same bytecode with synthetic process, context and package-manager state and real certificate histories from the verified bases. No APK code executes. The 190 checks cover stable reads, replacement and timestamp changes, both older versions, wrong users, hidden shared identities, signing and split mismatches, missing packages and invalid app state. No Android runtime behavior was measured.
