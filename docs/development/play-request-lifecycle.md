# What happens when an installer request disappears?

**Host experiment only. Keep the preview disabled.** An effective request for an ordinary installer is package-wide. Removing that request can leave a prior source approval relevant to storage, even when Android now rejects the source query. No Store binary, application, Android service or device was run.

## Run offline

From the repository root, use the trusted frozen checkout, disabled overlay7 tree, matching compiled framework jar and a private empty scratch directory outside the checkout. The runner uses the frozen JDK 21. Allow 200 MiB of temporary space.

```sh
FRAMEWORK_JAR="$OUT/soong/.intermediates/frameworks/base/framework-minus-apex/android_common/jarjar/framework.jar"
mkdir -m 700 "$SCRATCH"
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/request-lifecycle/test.py \
    "$FROZEN" "$TREE" "$FRAMEWORK_JAR" "$SCRATCH"
```

The [runner](../../scripts/play-merge/request-lifecycle/test.py) reuses the [compiled package fixture](play-request-declaration.md) and checks its source, framework jar, frozen source and disabled parser pins. The scratch subdirectory is removed on exit. There is no activation option. **217 assertions passed** on the reviewed inputs. Separate negative runs rejected a wrong jar, a non-private scratch directory and a one-byte policy change.

## What changed in the experiment

The [synthetic publisher](../../scripts/play-merge/request-lifecycle/Lifecycle.java.in) starts without permissions. The default publication retains that state. A separate in-memory experiment inserts one ordinary request into the test object between UID assignment and finalization at frozen `frameworks/base/services/core/java/com/android/server/pm/InstallPackageHelper.java` lines 428–429. It uses the concrete compiled `PackageImpl` because the production `ParsedPackage` interface has no such mutation method. This models a compatibility policy change. It supplies no publisher declaration, package signature, installation permission, trusted AppOp, consent, or update authority.

The positive input requires an explicit fictional choice for the same source, boot and generation, successful simulated reconciliation, one ordinary Owner identity, a fresh default operation, no restrictions, and exact artificial package, version, target, signer history and two-file inventory. Denial cases include stale choices, existing non-default modes, missing or changed files, extra users, shared identity, privileged packages and unavailable signing details. A publisher's own request remains unchanged. No real package identity is eligible. The signer and file objects are fixed strings hashed in memory. They model comparisons only. No certificate or APK verification occurs here.

## Decisions observed

Paths below are relative to frozen `frameworks/base/services/core/java/com/android/server/`.

| Simulated input | Eligible source query | Unarchive confirmation requested | Installer storage selected | Static and SDK library gate open |
| --- | --- | --- | --- | --- |
| No request, default mode | No | No | No | No |
| Effective request, default, ignored or errored | No | Yes | No | No |
| Effective request, allowed | Yes | Yes | Yes | Yes |
| Effective request, allowed, unknown-source restriction added | No | Yes | Yes | No |
| Request gone after replacement, reboot or opt-out, prior allowed mode still observed | No | No | Yes | No |
| Request gone, independently observed denial | No | No | No | No |

* `pm/ComputerEngine.java` lines 3937–3989 consult caller ownership, declaration, restrictions and source trust. The extracted library predicate at 3875–3885 also consults that query. No library data was enumerated. The unarchive branch in `pm/PackageArchiver.java` lines 827–844 assumes earlier checks passed. It can request a confirmation without source approval. It never performs an unarchive here.
* `policy/PermissionPolicyService.java` lines 279–292 skip the install request when building the reset list. The extracted loop at 707–725 therefore issued neither a UID nor a package reset for this operation. A synthetic unrelated operation reached both reset callbacks. This establishes one specific exemption. Persistence across a real replacement or reboot remains unmeasured.
* `StorageManagerService.java` lines 4573–4590 consider the allowed source operation independently of the request. The callback branch at 4989–5000 requested UID termination in exactly three of 16 simulated mode pairs, each a transition away from allowed. No UID was killed. The experiment cannot prove callback delivery, a remount, access to a file or revocation of existing descriptors.

## Consequences for a future product

A source choice and an install confirmation are separate. Do not treat source eligibility as session approval. A stale approval must block any new compatibility trial. Require explicit source revocation and verify effective mode, process and storage state before trusting opt-out, replacement or rollback. Recheck identity, users, restrictions, source and session ownership at delivery time. A package-wide record cannot itself enforce Owner-only scope when another user is later added.

The experiment assumes fresh package objects, caller and membership inputs, AppOp observations, process callbacks and single-threaded publication. It does not run the Android parser, PackageInstaller UI, permission service, Binder, package replacement, boot, storage daemon or an update. Keep the [ordinary installer checks](play-installer-consent.md), [OBB restrictions](play-installer-obb.md) and [Core and Store update requirements](play-update-policy.md) independent. No real Store installation is enabled by this result.
