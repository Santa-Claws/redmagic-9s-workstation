# Permission policy guard for the disabled Play preview

This is a host source review. The Play compatibility role stays disabled. There is no product selection, signing or device change here.

## Findings and decisions

* The donor changed how install-time permission requests treat an explicit denial, added a special INTERNET user-set flag and introduced hook paths for automatic grants, fixed overrides and blocking revocation. Several hooks look dormant with the present role and empty special permission set. The install-request changes apply outside that role. Use frozen Lineage AppIdPermissionPolicy, PermissionService and PermissionManagerServiceInternal together to keep existing grants, revocations, target-SDK checks and INTERNET policy. This does not implement a network switch.
* The donor also added system update restrictions for file verity and equal version codes with build-dependent exceptions. These were unrelated to scopes and lacked validation against this product. Restore InstallPackageHelper, InstallRequest and AndroidPackageUtils byte-for-byte and omit the donor-only PackageVerityExt. Keep all frozen signing, verity and package update checks. No properties are set.
* Restore SharedUserSetting and SharedUserApi. Synchronizing scope state across a shared UID would extend the user's selection to siblings. Exclude every package with a shared UID from the scope feature, even a single current member. Reject edits while holding the package lock, return empty scope state from filtered and unfiltered reads, clear all stored user states' scope fields on shared membership changes and discard scope fields on direct and bulk restore into a shared package. Derive flags only from an eligible package. Ordinary shared UID permission semantics still apply. Enabling scopes does not revoke an existing broad grant. Never present a shared package as restricted by these scopes.
* Restore the stock PermissionController KotlinUtils process restart decisions. Keep storage-scope dialog handling narrowly in GrantPermissionsActivity. Filtering only a temporary view model list left the backing list able to reintroduce scoped media during a follower request. Filter the mutable request lists and recheck merged lists. Keep original callback order, guard the target before delivering forced results and leave unrelated permissions available for normal prompts. A synthetic result here does not confer a framework grant.

This transform runs after the [ordinary app checks](play-ordinary.md) and before the [Javadoc correction](play-api.md). The integration build compares both permission service sources and KotlinUtils with the frozen originals and compiles them against the reviewed framework.

## Host regression

From the repository root, use the frozen source and a disposable copy of the disabled review tree after ordinary policy restoration. The first and last commands are read-only with respect to both inputs. The middle command edits only the disposable review. An orchestration script may already perform that step.

```sh
python3 -IB scripts/play-merge/permission-guard/test.py "$FROZEN" "$REVIEW"
python3 -IB scripts/play-merge/permission-guard/guard.py "$FROZEN" "$REVIEW"
python3 -IB scripts/play-merge/permission-guard/test.py "$FROZEN" "$REVIEW"
```

Both test runs passed on the reviewed host snapshot. The input review digest was `c7ef30cf0e351541e2216a4a1330eb78d0b15edb67d13871f9c4fe2e4a003780`. Output was `062fef09c8ac11fa4ee3eacfaa98107cd5864e7694543288b640f7065d9fcc84`. Other independent transforms may change whole-tree digests. Per-file pins enforce the actual inputs. Drift in all 16 individual input tests was rejected. Nine files match the frozen baseline exactly, three are edited and one donor-only file is removed. No staged Java or Kotlin references to the removed helper, newly-installed user API or shared scope synchronization remain. Existing host Kotlin and Java source discovery still covers the restored inputs.

The test compiles reviewed method bodies using javac with annotation processing disabled and runs Java assertions. It exercises eligible and unauthorized edits, missing packages and users, system UID, joining and leaving a shared UID, stale state under both users, mixed media and microphone requests, follower list filtering and undeclared media results. Android objects, access decisions, media classification and persistence notifications are fixtures. The extracted setter stops after the locked update, before process management. No Binder, on-disk migration, activity lifecycle, framework build or hardware behavior is proven by this fixture.

Before enabling a product, exercise real signed shared-UID test packages across membership changes and reboots. Verify broad grants and revocations directly, denied install requests, stock update rejections, pre-existing grants, split media prompts, simultaneous requests, mid-dialog scope changes, callback ordering and cache invalidation on the actual build. Test fail-closed behavior when scope settings cannot be persisted. Contacts provider policy, C2DM and public API review are separate work.
