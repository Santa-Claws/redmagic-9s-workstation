# Hidden API checks for the disabled Play preview

Keep the preview disabled. The internal-only revision repairs the observed annotation drift. Its client library still has 15 references that ART can restrict for an ordinary app targeting SDK 36 on the stock baseline. Check these before proposing any installation. These measurements use a frozen Lineage build for tiro and two reviewed source overlays. No device, keys or network access were used.

## Reproduce on a trusted host

Use the private build outputs from the [graph check](play-graph.md) and the matching reviewed preview directory containing `inventory.json` and `tree/`. Run from the public repo root. The optional graph argument names the isolated graph's **out** directory, separate from the stock out directory. Retain the graph workspace layout including the sibling `narrow/` tree for revision 5.

```sh
CHECK=scripts/play-merge/hidden-check
python3 -IB "$CHECK/audit.py" "$FROZEN" "$STOCK_OUT" "$PREVIEW" --graph-out "$GRAPH_OUT"
```

The audit reads the master and shard 8 as data and compares five pinned rule or build blocks for stub flags, annotation flags and final flag generation. It also checks the preview inventory and hashes, stock removed signatures, 26 static lists, 743,525 stub flag rows, 8,333 annotation rows and 743,557 final flag rows. The blocks describe the build recipe only. They cannot authenticate which sources Soong read or show that a candidate DEX exists. Retain the original graph invocation and staging evidence separately. See the [API graph replay](play-api-graph.md) for SDK surface checks.

For the deeper probe, use a private scratch directory and preserved trusted host compile inputs. `HOST` contains the probe's `gen/` and `base/android/annotation/SuppressLint.class`. `LIB` contains the library stage's `src/` and `relocated.jar`. Normal cleanup can remove these. This probe depends on the reviewed host artifacts and does not recreate them from a clean checkout.

```sh
TMPDIR="$SCRATCH" python3 -IB "$CHECK/probe.py" "$FROZEN" "$STOCK_OUT" "$PREVIEW" "$HOST" "$LIB"
```

This runs JDK 21 javac at source level 17 with annotation processing off, then class2nonsdklist using the stock stub flags and member dump mode. It also runs D8 with minimum API 36 and Veridex with target SDK 36 on the relocated client library, using the 48 stock boot DEX inputs as stubs. Outputs are temporary. The host compile emitted 73 warnings including missing Kotlin annotation enum constants, plus deprecation and unchecked operation notes. No graph commands or candidate code run. Use trusted toolchains and inputs even with the digest checks.

To inspect previously retained probe artifacts, add `--reports "$REPORTS" --dex "$DEX_ZIP"` to the audit invocation. Reports are the matching `members.txt` and `flags.csv`. The optional DEX scan invokes the pinned Veridex binary. A successful exit means the observations match the pins, including the known risks.

## Framework observations

| Preview | Changed core/location Java + selected generated sources | Owners | Members | Stock → candidate annotation rows | Lost nonblocked stock members |
| --- | --- | ---: | ---: | ---: | ---: |
| 4 | 130 + 17 | 810 | 39,071 | 963 → 965 | 1 |
| 5 | 129 + 17 | 806 | 38,510 | 944 → 944 | 0 |

Only owners present in each host compilation contribute to its comparison. Restoring stock sources changes that set. This test excludes three unrelated generated interfaces and omits generated R and Manifest members from new static list overlap checks because product resource linking is pending. Neither sample showed a new direct non-resource member or package match against the static lists or loss of a listed stock member within the sampled owners.

In revision 4, ApplicationPackageManager lost its unsupported constructor taking ContextImpl and IPackageManager. A constructor taking Context instead and the methods `findPackage(String,long,Bundle)` and `updateListOfBusyPackages(boolean,List)` gained unsupported entries. Revision 5 preserves the original constructor and removes the three extra entries. The revision 5 annotation sets match exactly in the sampled classes. A missing annotation gives no assurance of access. Unclassified members normally end up blocked in hidden API list generation.

## Client library findings

Of 226 Veridex references, 176 matched SDK members, four matched unsupported members, 15 matched restricted members and 31 were unresolved on stock. The same client DEX was checked for both previews.

| Owner | Blocked | Target-limited |
| --- | --- | --- |
| IActivityManager.Stub.Proxy | getContentProvider, setServiceForeground, startService | constructor (O) |
| IPackageManager.Stub.Proxy | getApplicationInfo, getPackageInfo, resolveContentProvider | |
| ICarrierConfigLoader.Stub.Proxy | getConfigForSubId, getConfigForSubIdWithFeature, getConfigSubsetForSubIdWithFeature | constructor (O) |
| Context | getUser (also test API) | |
| BackgroundThread | getHandler | |
| ContentProviderHolder | mLocal | noReleaseNeeded (P) |

The four unsupported references are the ContentProviderHolder constructor taking ProviderInfo, its provider field, Context.getUserId and the IPackageManager.Stub.Proxy constructor. Among the 31 stock misses, 20 match candidate members directly, two have candidate base-class matches on AppSwitch and nine have inherited stock public matches. These are explicit signature matches. Actual ART resolution, access, class-loader identity and execution paths remain untested.

The loader uses createPackageContext with code inclusion in a client process. Inspect the actual class loader and ART domain using the logic in `art/runtime/hidden_api.cc` before concluding which restrictions apply. System image placement and compilation with platform APIs alone do not establish platform-domain access. Check proxy construction and linkage before testing individual calls. Prefer current-user SDK calls where semantics match, a lifecycle-managed executor for asynchronous work, and narrow framework-owned operations that preserve caller identity and permission checks. Avoid global exemptions or widening hidden API flags.

## Restricted profile

The [339-file preview](play-restricted.md) regenerates 13 interface sources from its own 12 AIDL inputs and uses three matching resource sources. The digest ignores just the paths in the generated AIDL invocation comment. It requires the exact rest of each file. The earlier host inputs included additional generated permission constants, a configuration resource and a different proxy generator. They remain historical controls and are ineligible for this check.

The restricted host probe found 792 owners and 38,188 members. The 939 annotation records in scope matched stock with no loss of a nonblocked member. The graph check also matched the five rule and build blocks. This does not cover the full product DEX.

The disconnected client library still has 12 blocked, two max-target-O and one max-target-P reference, plus four unsupported and 175 SDK links. Of 30 stock misses, 19 are exact candidate matches, two are inherited from candidate types and nine have public base-class matches. These descriptors say nothing about runtime reachability. Keep the client loader off. Do not grant an ART exemption to make this test pass.

## Remaining gates

Build the actual boot classpath and APEX fragment DEXes with product resources and relocated Java inputs. Regenerate stub DEX flags, removed lists and per-fragment and monolithic annotation merges. Verify consistency and hidden API encoding, then scan the real client DEX against the resulting flags. Test package loading and Binder paths with enforcing SELinux and no exemptions on an isolated, separately approved target. Neither a host javac pass nor a clean public signature replay proves these gates.
