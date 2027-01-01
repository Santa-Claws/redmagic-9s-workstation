# Android 16 package ownership after process startup

The [first-start experiment](play-sdk-bound-state.md) found that an app can start with stale stopped flags. A second problem is that its own package queries can omit other packages. This test checks what system_server could independently establish about the process and installed packages. It runs on the build computer, discards its answer and grants no privileges.

## Observer lifecycle

1. In a scratch copy of ActivityManagerService, record the first ordinary Java bind for a candidate Owner process. Require the finish-attach callback path and exclude backup, instrumentation, sandbox, wrapper and debug starts. Match the allowlisted historical package, process, UID, version, ABI and split set. Keep a single pending reference on ProcessRecord. Changing the start sequence or deactivating the record clears that reference.
2. Only the successful finish path can consume it. Check PID, caller UID, start sequence, live Binder, thread readiness, process identity and the PID map under the activity manager lock. Compare the underlying Binder because ApplicationThreadDeferred wraps the original application thread. A failed comparison consumes the pending reference too.
3. Queue a one-time job on BackgroundThread. Recheck the process under the activity manager lock, release that lock, acquire an unfiltered package snapshot, review and close it, then check the process under the lock again. There is no persistent result, retry, change to binding or permission decision.

The [package check](../../scripts/play-merge/sdk-bound-server/OwnerPackages.java) looks for the exact Owner app ID across all package states, disabled system packages and shared users. Require an explicit installed, launched, active user record. The default Android user state would otherwise look installed. Compare both signer histories, package and parsed paths, code flags, version and split names. The historical Core declaration of a legacy shared name is allowed only with its leaving flag and without an actual shared assignment.

## Reproduce offline

Use the same private inputs and empty scratch directory as the [client check](play-sdk-bound-state.md).

```sh
python3 -IB scripts/play-merge/sdk-bound-server/test.py \
    "$FROZEN" "$STOCK_OUT" "$OVERLAY_TREE" "$CATALOG" "$HOST_DEPS" "$SCRATCH"
```

* The [runner](../../scripts/play-merge/sdk-bound-server/test.py) checks the services build edge and a SHA-256 digest over 154 ordered dependency paths and file hashes. The unmodified control matched 53 classes in the original build. Of those classes only ActivityManagerService and ProcessRecord changed in the trial. The runner also compiles the observer, package check and a server-local copy of the pinned snapshot comparison. Bytecode checks locate the bind and finish calls.
* All 14 Android 16 host tests passed. Eight cover the client and six exercise the server package logic using actual parsed metadata for the 19 archived APKs, modeled PackageSetting instances, verified public signer certificates and synthetic maps. The bridge exposing the comparison to tests stays on the host.
* The [lifecycle replay](../../scripts/play-merge/sdk-bound-server/replay/) uses the compiled observer with JVM doubles for its collaborators. It applied 16 changes at each of three points, before finish, after enqueue and during package review. All 48 cases rejected stale observations. It also checked forwarded Binder identity, one-shot consumption, handler refusal, lock ordering around package inspection and cleanup on exceptions.

## Remaining limits

Process and package snapshots are separate. A change and reversal between checks could go unseen. Binder liveness alone cannot establish who owns the remote endpoint. The replay cannot measure real process death, startup timing or lock scheduling. No observed result feeds an authorization path. The APKs were parsed as data and no platform image was deployed. The [newer Core process model](play-process-generation.md) requires separate review before extending this historical fixture.
