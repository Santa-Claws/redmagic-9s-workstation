# Testing startup values against framework flag consumers

[Startup V2](play-sdk-startup.md) checks an immutable dictionary against the authenticated configuration 179. The disabled [entry](../../scripts/play-merge/sdk-entry/StartupEntry.java.in) discards the decoded value. This [host experiment](../../scripts/play-merge/sdk-projection/) tests the next conversion in isolation. It leaves the older joint build, its disabled `GmsHooks.init` and `setConfig`, the companion and the phone untouched.

## Reproduce

Use the inputs and prerequisites from [Startup V2](play-sdk-startup.md). Here `JOINT_CLASSES_ROOT` must directly contain `tree/frameworks/base/core/java` and `classes/com/android/internal/gmscompat` from the original [joint compilation](play-sdk-joint.md). `BUILD` is the separate revision 7 standalone host build. Use an empty private directory with mode 0700 outside the inputs and repository.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-projection/test.py \
  "$FROZEN" "$STOCK_OUT" "$JOINT_CLASSES_ROOT" "$BUILD" "$CATALOG" "$CACHE" "$SCRATCH"
```

The runner repeats the signed holder, parser and dictionary checks. It copies six digest-pinned class files for `GmsCompatConfig`, `GmsFlag` and their nested classes into a temporary classpath. It compiles the experiment against SDK 36 and those classes. Only the unchanged `GmsCompat.hasPermission` method comes from the pinned outer class source. The process context, package manager, grant state, hook accessor and collection implementations are host substitutes. No real grant, parcel, component, callback or process startup is exercised.

## Failure and replay

* `GmsCompatConfig.java:38,67–68,131–136` leaves the self-check cache null after ordinary construction. Parcel creation normally derives it for an enabled process. The first guarded `GmsFlag.shouldOverride()` calls `GmsCompat.hasPermission` and reproduced a null dereference in `shouldSpoofSelfPermissionCheck` on a bare config. The experiment initializes an empty cache. Any attempt to consult the permission override branch fails the test.
* All 33 boolean settings across 21 namespaces and two Gservices strings matched the reviewed dictionary. Three settings have a single NONE_OF guard. The test changed synthetic grants through neither, coarse location, both, contacts and neither. Across 165 boolean applications, 10 string applications and 30 permission checks, guarded writes left the original value intact whenever the corresponding permission was granted.
* Both version ceilings, the FIDO default list and six component settings matched as data only. Mutating the first projection left a second independent copy and the dictionary intact. Zero, the earlier version 170 word and all 64 one-bit changes were refused.

The word selects one pinned layout. It provides no identity or freshness guarantee on its own. This partial projection deliberately excludes stubs, spoofed permission checks and broker bypasses. It cannot represent a complete policy or satisfy callers needing those sections. Never publish the mutable object into live hooks. A future consumer needs explicit subset semantics, authenticated process and revision binding, invalidation on holder or process changes and an Android runtime test of permission transitions. Login, Store installation and application compatibility remain unverified.
