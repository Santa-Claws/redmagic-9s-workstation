# Revoking a source while an install awaits confirmation

**The reviewed Store remains ineligible.** Neither [reviewed base](play-installer-options.md) declares the ordinary request. A current trusted signer and matching inventory are necessary for identifying a release. They cannot substitute for an explicit publisher declaration. A [synthetic declaration](play-request-declaration.md) would also change package-wide unarchive and query behavior. This experiment adds no declaration, authorization, installer, platform patch or activation option.

## Reproduce offline

Run from the public checkout with the frozen Lineage 23.2 source and its JDK 21.

```sh
python3 -IB scripts/play-merge/installer-isolation/test.py "$FROZEN"
```

The [runner](../../scripts/play-merge/installer-isolation/test.py) checks SHA-256 pins, reuses the [confirmation server fixture](../../scripts/play-merge/installer-confirmation/README.md) and [committed signer comparison](play-installer-committed.md), and compiles in a temporary directory. The [host prototype](../../scripts/play-merge/installer-isolation/Trial.java.in) models a fictional ordinary publisher with its own explicit request. All signers and service responses are synthetic. No APK, certificate verification or real installation is involved.

## Where acceptance survives

Source paths below are under frozen `frameworks/base/services/core/java/com/android/server`.

* `pm/PackageInstallerService.java` 1741–1752 enforces a privileged responder and holds the sessions lock during delivery. `pm/PackageInstallerSession.java` 5463–5489 records acceptance under the session lock and queues another install pass. The first branch of `computeUserActionRequirement` at 1120–1123 returns immediately on that bit. See 2996–3023 for the resumed path.
* Verification completes asynchronously at 3998–4012. The successful non-staged case at 4156–4164 can dispatch directly or wait for dependency resolution. The latter also calls `install()` at 4187. A check only at prompt time cannot guarantee fresh source approval here.
* The three stock comparisons change simulated approval just before response, after response or before successful verification completion. All reach a **dispatch marker** in the extracted branches. Other Android checks may independently stop an actual installation. These observations do not show a successful install after revocation.

## Defensive design and test results

Keep the existing [source and prompt checks](play-installer-consent.md). Limit any future trial to a single ordinary Owner source, one sealed and committed session, one explicit system confirmation and a non-staged single target. Reject shared UIDs, preapproval, privileged or special sources, transfers, silent operations and dependency installs. The host assumes an eligible prompt already exists. Its extra veto checks the current session, UID membership, signer and lineage, verified inventory observation, explicit declaration and fresh approval at response, resume and final dispatch. The veto consumes stages in order. Replacement or revoke/reapprove changes the assumed generation even when identity fields match again.

**66 guarded traces passed** across three change points. Only unchanged positive controls reached dispatch. Three explicit refusals aborted. Wrong responder, missing session, repeated or skipped stages and a failed verification result also passed their controls. The runner extracts the real decision fragments, including the verification result branch. Handler sequencing, service replies, phase checks and generation invalidation are host models. A veto ends the trace. The fixture does not implement Android failure cleanup.

**22 storage pairs plus unrelated and shared member controls passed.** At `StorageManagerService.java` 4573–4590 the prototype excludes the reserved source name anywhere in UID membership from the AppOp-only installer mount branch even after signer drift or opt-out. This denial uses the name only to remove access. It never grants anything. Unlike a [fresh identity selector](play-installer-obb.md), loss of signer evidence alone cannot revive installer mode. An independent privileged install grant still follows stock behavior and disqualifies the source. Unrelated installers retain stock behavior. This is a narrow mount comparison, with no coverage of earlier special modes, UID reuse after package removal, surviving processes, open descriptors or FUSE access.

## Remaining blocker

A production implementation needs a trustworthy revocation generation covering source AppOps, package publication, user restrictions and session ownership. An asynchronous listener or another package query alone cannot prove continuity, especially across revoke/reapprove. Never perform remote AppOps, PM or file verification while holding installer locks. Reject uncertain state, propagate failure through normal session cleanup and ensure queued work cannot proceed after invalidation. Preserve all platform signature, policy, dependency and developer verification checks.

The next experiment should race actual AppOps invalidation against handler resume and final PM handoff in an isolated system-server fixture. Include process recreation, session abandonment and UID reuse. Demonstrate cleanup, no stale installer mount and no committed target before considering a product change. No such atomic binding or current eligible Store is established here.

The [AppOps replay](play-installer-appops.md) shows why a final allowed mode or a delayed observer can overlook intervening revocation.
