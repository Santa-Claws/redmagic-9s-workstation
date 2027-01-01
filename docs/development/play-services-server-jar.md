# Offline Android 16 system server packaging

[This replay](../../scripts/play-merge/services-server-jar/test.py) takes the [privacy-reviewed](play-services-privacy.md) disabled framework and service sources through the final aligned services.jar. It keeps all outputs off the phone. The jar is an input for further host testing. Google Play stays disabled.

## Run

Use the read-only frozen source, matching stock build outputs and JDK 21 from the [module replay](play-services-graph.md). Set `SOURCE_RUN` and `PRIVACY_RUN` to the private directory names from [source staging](play-services-source.md) and privacy staging. Use `review` for the latter if following the documented privacy command.

```sh
umask 077
work="${LAB:?}/companion-lab"
python3 -IBu scripts/play-merge/services-server-jar/test.py "$LAB" \
  "$work/services-source/${SOURCE_RUN:?}" \
  "$work/services-privacy/${PRIVACY_RUN:?}"
```

The stock checks require more than 7 GiB free disk and 12 GiB available memory at stage boundaries. Allow another 1 GiB of free space for temporary files. The JVMs run sequentially, with four active processors and at most 5,800 MiB heap. R8 uses 4,096 MiB. On success the script prints the new private `passed.*/services.jar` under `$work/services-server-jar`. Discard that run directory to undo staging. No system or build output needs restoring.

## Evidence

* The checks authenticate Ninja shard 8, 358 named inputs including stock jars and rules, the lock transform description and the host tools. No Ninja rule or generated shell command runs. Both source inventories have 156 files. The 29 privacy edits are under framework core Java and leave the server sources unchanged.
* On stock, merging raw javac shards before repackaging produces the same entry bytes as all 43 separately repackaged shards, excluding directories and the jar manifest. The replay then uses the original shard order. Stock core merge, JarJar, priority injection, full implementation merge, R8 dex jar and aligned jar all match the corresponding build outputs byte for byte.
* The candidate rebuilds both framework headers, then compiles 7,200 service classes in one javac invocation with the stock processors. It repackages these together. Relative to the stock repackaged classes, 216 entries differ, 30 appear and two old generated ProtoLog names disappear. Other server modules are pinned stock artifacts. Their sources have not been recompiled against the changed headers.
* The [ASM check](../../scripts/play-merge/services-server-jar/LockCalls.java) counts net injected static calls by enclosing class, method, descriptor and lock hook. The original AppsFilterImpl lock sites move to `grantImplicitAccess2`. The new `onGosPackageStateChanged` adds one process-lock boost and two resets. `GosPackageStatePmHooks.set` adds one package-manager boost and eight resets. Multiple reset instructions cover different exits. Matching counts cannot prove correct control flow or absence of deadlocks.
* R8 uses both regenerated framework headers in the 30-library input set and retains all nine stock rule includes. Both runs report the same five warnings about `Duration.isPositive()` in stock SoftwareRateLimiter. The aligned jars have identical contents across 63 non-DEX entries, including the manifest.

| DEX | Stock method IDs | Candidate method IDs | Remaining IDs | Candidate definitions |
| --- | ---: | ---: | ---: | ---: |
| classes.dex | 64,309 | 64,330 | 1,206 | 6,902 |
| classes2.dex | 65,240 | 65,330 | 206 | 6,778 |
| classes3.dex | 20,046 | 20,046 | 45,490 | 1,968 |

The candidate has 15,648 definitions, with 15 added and three removed relative to stock. The remaining IDs refer to this partition only. R8 may redistribute classes in another build. The aligned stock SHA-256 is `5952505346b3048ef79e0745448cfd54fabcf7df6584964f5bc5b7c2331f60e2`. The aligned candidate SHA-256 is `6ab37dc5228d97a87f9e8fa7097476dde1560a1042ad7d8b5143b4dbc8f4bc1f`.

## Remaining checks

The disabled registry returns default hooks. The final DEX omits the service classes GmsCoreHooks and GmsCompatPkgParsingHooks. Future changes to the registry require a fresh R8 review. Package state and installer helper classes remain in the jar. PrivilegedInstallerHelper enforces the existing INSTALL_PACKAGES permission for its busy-package list. This packaging result says nothing about caller eligibility or install consent.

The replay uses the stock build graph and a single candidate javac batch. A fresh Soong build can differ in ordering or expose downstream source incompatibilities. ARM64 services dexpreopt with matching framework and mainline boot images, Binder integration, actual startup and phone behavior remain untested here.
