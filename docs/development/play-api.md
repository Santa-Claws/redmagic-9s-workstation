# Disabled preview API audit

The reviewed snapshot
`30f244f0d41a23617ea635c7206ea5da053881e2e98b2afe100b315897b30ae8`
has **no missing or unexpected declarations at the tested level**. The audit
found several APIs with limited or no use in the disabled preview. A successful
Android API build remains **Not tested**.

Run from the repository root with a JDK, Python 3, the frozen source tree,
the original review input and an existing private scratch directory outside
both source trees and the repository.

```bash
python3 -IB scripts/play-merge/api-audit/check.py "$frozen" "$stage/review" "$scratch"
```

The script calls `reviewed.generate`, verifies the snapshot and frozen
signature hashes and parses Java with `JavacTask.parse` in temporary storage.
It runs neither Android builds nor annotation processors. It compares the
visible Java delta in both directions against the signature delta. It rejects
a new review digest until independently reviewed.

## Observed changes

| Signature file | Reviewed delta relative to frozen Lineage |
| --- | --- |
| framework public `current.txt` | Byte-identical |
| framework `system-current.txt` | 24 new types and 170 added members, including the moved method |
| framework `module-lib-current.txt` | `GmsModuleHooks` and seven methods added. `Context.getUser()` moved to system |
| libcore `module-lib-current.txt` | Byte-identical after trimming `enableDynCodeLoadingChecks` |

The system file includes a new section for the existing public
`android.os.BaseBundle`. Its two added methods count as members. The Java
overrides of `Object.equals` and `Object.hashCode` on `StorageScope` and
`GosPackageState` are excluded from the comparison. The annotation on
`Context.getUser()` changed from the module client to the default privileged
client. It retains `@TestApi`. The frozen test signature already lists it.
The system and module files therefore agree with the preview's client
annotations. Check the test surface and combined module stubs during a build.

The parser covers 100 reviewed Java paths under
`frameworks/base/core/java/android/` and `libcore/`. It examines declared
types and public or protected members, including interface fields, explicit
constructors, `@hide` and `@SystemApi` client visibility. It compares owner,
name and simplified parameter, return and field types. It normalizes qualified
type names and varargs. It does not resolve imports or inheritance, validate
constant values, modifiers, nullability or other annotations, generate
implicit members, model API flags or compare generated AIDL, Kotlin and
resource surfaces. Same-name types and annotation-only drift can escape
this check. Compilation of the changed code alone also cannot establish
API compatibility.

## Targeted Metalava differential

The frozen JDK 21 and existing Lineage output directory can supply an
additional check. Use only trusted local build artifacts. The script pins
the previously built Metalava jar by SHA-256. The classpath uses the local
framework and Conscrypt intermediates, AndroidX annotations and the frozen
`core-for-system-modules.jar`. Omitting the latter produced false differences
in qualified functional types and inherited Object methods.

```bash
python3 -IB scripts/play-merge/api-audit/metalava.py "$frozen" "$stage/review" "$scratch" "$out"
```

The initial uncorrected run added two `InvalidJavadoc` warnings. Both
`PackageInstaller.SessionParams.maxAllowedVersion` and
`Parcel.mCallMaybeOverrideBinder` used inline `{@hide}`. The shared [review generator](../../scripts/play-merge/reviewed.py)
now calls [repair](../../scripts/play-merge/hide_tags.py) after the
[permission guard](play-permission-guard.md). It verifies the incoming digest
and both field names before converting those two tags to block `@hide`.
Both audit commands and the preview consume that same corrected snapshot.
The signature files and original input tree stay untouched.

The differential runs one JVM at a time against the 58 matching original
and 92 corrected framework Java files. It compares full declaration text
by owner in both directions, byte-compares emitted removed APIs, and
compares diagnostic counts and text after removing variant prefixes, line
numbers and terminal colors. Declaration ordering is ignored. The 195
system additions include the section header for `BaseBundle`.

| Surface | Generated additions | Removals | Errors before and after | Warnings before and after |
| --- | ---: | ---: | ---: | ---: |
| Public | 0 | 0 | 132 | 29 |
| System | 195 | 0 | 160 | 44 |
| Module-lib | 8 | 1 | 160 | 44 |

**All six standalone Metalava processes exited 255.** They emitted
signatures despite existing errors including `RequiresPermission` and
`DeprecationMismatch`. All three declaration deltas matched, with unchanged
diagnostics and removed files after the Javadoc correction. A zero exit
from the comparison script means only that these comparisons passed.
The partial source sets omit full platform dependencies, annotation
merging, release flag selection and Soong baselines. They do not exercise
API lint, released compatibility or compiled stub consumers. No stale
signature needs editing on this evidence.

## Source review before freezing interfaces

1. `SpecialRuntimePermAppUtils` has a private constructor and no API members.
   Its empty class declaration matches its source. Remove its system exposure
   if unused. Keep `@hide` and remove `@SystemApi` together for internal helpers.
   Review `AndroidAutoPackageFlag` and `GmsCorePackageFlag` similarly. No direct
   Java consumers of those types appeared in the reviewed subset. Search the
   full product and companion sources before dropping them.
2. `GmsCompat.maybeEnable` does nothing and the eligibility checks return false
   in this snapshot. The exported methods still exist. Keep the disabled
   policy and test callers that depend on these values. An API declaration
   does not demonstrate functional sandboxed Play.
3. Six of seven `GmsModuleHooks` methods have direct calls in the reviewed
   subset. `interceptSynchronousResultReceiverException` has an implementation
   but no direct caller there. Confirm the intended consumer before publishing
   this method. Preserve module visibility for the Bluetooth, NFC and
   DeviceConfig call sites that remain.
4. PermissionController's modified `GrantPermissionsActivity` uses `getUser()`
   in two package-state lookups. If narrowing the system surface, first
   validate the caller's actual SDK and user semantics. Restore the original
   client annotation and both signature entries together only if those call
   sites no longer need system exposure.
5. Do not edit signature files alone. Narrow source annotations first,
   regenerate in disposable storage, review the exact generated delta and
   rebuild consumers. Preserve the pinned input and disabled state.

## Android build acceptance

In the frozen tree, `frameworks/base/core/api/Android.bp` supplies the input
filegroups and `frameworks/base/api/StubLibraries.bp` defines the checks.

| Soong module | Current and removed files under `frameworks/base/core/api` |
| --- | --- |
| `api-stubs-docs-non-updatable` | `current.txt`, `removed.txt` |
| `system-api-stubs-docs-non-updatable` | `system-current.txt`, `system-removed.txt` |
| `module-lib-api-stubs-docs-non-updatable` | `module-lib-current.txt`, `module-lib-removed.txt` |
| `test-api-stubs-docs-non-updatable` | `test-current.txt`, `test-removed.txt` |

Use an isolated product build with normal validation enabled. Require
`m checkapi` to pass. The frozen `build/soong/java/droidstubs.go` registers
the current API checks with that target and compares generated current and
removed files via unified diffs. Expect zero differences against the reviewed
files and unmodified removed files. Build the stub modules and their consumers
as well, including the applicable API lint and released-compatibility checks.
The test module disables its last-released check. The module-lib stub flags
include privileged APIs for stub purposes, so check that module consumers
still resolve `getUser()`. An existing stub jar from the frozen build cannot
verify this snapshot. Do not bypass validation or automatically accept new
baselines.
