# Core router lookup after Android 16 package parsing

The [startup check](play-sdk-core-init.md) identifies the private single-user router in both reviewed Core clusters. **Changing attach-time provider selection alone would leave two additional failure paths.** A direct cold lookup checks the singleton permission again. A running process can encounter the same check as the user unlocks. The provider object also reads the flag independently when attached.

## Reproduce offline

Use Python 3.11 or later, the frozen Linux x86-64 tools, the matching tiro build output directory and a private scratch directory.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-core-lookup/test.py "$FROZEN" "$STOCK_OUT"
```

The pinned ARM64 framework.jar disassembly and 34 host checks passed. The compiled ParsedProviderUtils reads styleable index 16, ORs 0x40000000 into the flags and calls setFlags at DEX offsets 00d1–00da. PackageImpl.markNotActivitiesAsNotExportedIfSingleUser reads those flags and changes export state. Neither operation strips the bit. This checks the existing Lineage build output without loading guest code.

The harness extracts pinned Java methods and decision blocks from frozen sources. Synthetic records represent two users with the same app ID. Fixtures supply the collections, process state, denied cross-user permission, ordinary callers, simple authority-only URIs and no clone redirection. It checks coexisting registrations and removals sequentially. Real concurrent execution, Binder authorization, PM resolution, process delivery and app behavior remain untested.

## Where metadata matters

Server paths below are relative to `frameworks/base/services/core/java/com/android/server`. The registration, PM calls and publication sequence are source traces.

* **Registration and selection.** `pm/resolution/ComponentResolver.java` lines 298–334 and 780–803 register authorities and check conflicts. `pm/ComputerEngine.java` lines 4798–4855 and 4911–4950 use distinct direct and process-list paths. Both reach generated metadata through `ComponentResolverBase.java` lines 141–165 and 190–237. Keep the shared parsed declaration immutable.
* **Direct lookup.** `am/ContentProviderHelper.java` lines 193–309 check existing records and possible Owner fallback. Lines 382–405 call isSingleton on the resolved provider before the association and permission check. With the bit set and permission denied, the extracted check throws even for Owner. Lines 736–765 publish using the server's records. Adjusting a client copy alone cannot fix this.
* **Unlock.** `am/UserController.java` line 952 reaches `ContentProviderHelper.installEncryptionUnawareProviders` lines 1394–1441. The full package provider array comes through `pm/parsing/PackageInfoUtils.java` line 338. The singleton expression runs even when the process name differs. Both matching and mismatched process cases threw with the flag retained. The surrounding catch can skip subsequent providers in that package.
* **Isolation.** `am/ProviderMap.java` lines 75–190 prefer singleton entries over per-user name and class maps. With ordinary records the test kept user 0 and user 10 separate through removal. `am/ContentProviderRecord.java` lines 139–142 require matching UID for local execution. The ordinary component check in `core/java/android/app/ActivityManager.java` lines 5426–5451 and AMS.isValidSingletonCall can match the same app ID across users. Preserve the earlier incoming-user and URI-grant checks in ContentProviderHelper lines 1570–1648.
* **Client attachment.** Under `frameworks/base/core/java/android`, `app/ActivityThread.java` lines 8857–8879 cache provider authorities by user. `content/ContentProvider.java` line 2678 derives mSingleUser from the attached flags. In validateIncomingUri lines 2809–2845, an explicit different user was rejected with the bit clear and passed with it set. Wrong authorities failed in both cases. This isolated method result says nothing about whether an external caller can obtain the handle.

## Port constraint

The untrimmed Android 16 review donor's `ActivityManagerService.isSingleton` lines 13953–13972 return false for an ordinary single-user component denied INTERACT_ACROSS_USERS when GmsCompat.isEnabledFor accepts its application. This applies across eligible packages. The donor's `pm/ext/PackageExtInit.java` lines 83 and 132–165 check Core's signing certificate and minimum version 210000000. Its `core/java/android/app/compat/gms/GmsCompat.java` lines 147–173 use package identity and privileged state. Its ContentProvider still derives mSingleUser from the supplied flags. The disabled preview keeps eligibility false.

For a future isolated trial, require exact reviewed identity and private router shape on fresh per-Owner generated metadata across all three selection paths. Check both server records and attached client flags. Retire stale records and clients on replacement or eligibility changes before assessing separation again. Preserve Android's [cross-user restrictions](https://source.android.com/docs/devices/admin/multiuser-apps). This audit grants nothing and makes no framework changes.
