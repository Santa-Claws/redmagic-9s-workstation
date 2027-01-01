# Core launch receipt and authority ownership

A package manager component lookup can succeed even when its authority is missing or routes to another component. The disabled [admission check](play-sdk-core-admission.md) can use [authority.extend](../../scripts/play-merge/sdk-core-authority/authority.py) on the pinned OwnerAdmission source before staging. The function returns source text and rejects a changed input. The receipt and provider projection review switches stay off outside disposable host classes.

The check verifies the previously captured Owner UID, checks the exact private Core router by component name, then resolves its fixed authority on the **same Computer** with flags zero, user zero and the checked application UID. It checks the generated record and the current scanned declaration after each lookup. A failed lookup, denied visibility or inconsistent result suppresses the observation. The normal reply remains available. No second identity, URI grant, authority value from an app or fallback provider participates. The Store path still performs zero provider lookups.

## Android 16 path

In the frozen Lineage 23.2 tree, `services/core/java/com/android/server/pm/ComputerEngine.java` lines 4798–4855 under `frameworks/base` split the authority, check the target user, call `ComponentResolverBase.queryProvider`, enforce user boundaries and check component state and visibility. The fixed name has no user prefix. The Owner UID keeps the lookup in one user. The clone redirect in `core/java/android/content/ContentProvider.java` lines 159–162 covers media. The resolver reads the authority index and generates package metadata. This path never acquires a provider, starts an app or calls the receipt generator.

The [host test](../../scripts/play-merge/sdk-core-authority/test.py) extracts those two package manager methods and runs the ordinary same-app branch of `shouldFilterApplication` and `isCallerSameApp` from ComputerEngine lines 2584–2622, 2665–2682 and 2327–2344. It uses the provider registration test's actual Android registration logic, a single package state and the two distinct indexes. The Binder caller, user service, instant-app response, enforcement and package map are host inputs. Independent injected denials test the receipt's handling of a blocked result. Cross-user grant checks, sandbox and isolated UID handling, clone redirection and unrelated-app visibility are outside the replay.

## Replay

Use the private [provider trial inputs](play-sdk-core-provider.md) with the historical signed Core 264032035 and Store 85354840 split sets. Use an empty private scratch directory.

```sh
python3 -IB scripts/play-merge/sdk-core-authority/test.py \
    "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" "$CATALOG" "$HOST_DEPS" "$SCRATCH"
```

All 27 host tests passed, including three new cases. They cover enforcement and visibility denials, removed registration, a stale registry from a separate parse of the same signed package, a rebuilt index, a different provider mapped to the same key, 13 damaged authority results and changes to update time, component override and stopped state. The host resource parser warned about unknown chunks of type 200. The package scan still produced the expected 42 Core providers.

A previous record remains unchanged after removal. This is a consistency check within one snapshot. A newer snapshot can supersede it immediately. A replacement with the same captured fields and a coherent new registry can pass. Testing live publication, old handles and concurrent replacement still requires an isolated Android system with real package manager and Binder callers. No Google app code runs, and the receipt cannot authorize any operation.
