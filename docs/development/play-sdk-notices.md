# App-local notification dismissals

**Disabled host variant.** This builds on the [startup projection](play-sdk-policy.md). It removes the companion's unsupported package-state writer and settings link. It leaves the actual platform, client library, caller checks and Play Integrity behavior untouched. There is no runnable Play session, policy editor, device install or signing step.

## Replay

Use the restricted revision 6 host build and its matching companion. Set `SCRATCH` to an absolute private directory and run from the repository root.

```sh
set -eu
set -- "$BUILD"/companion.*/
test "$#" = 1 && test -d "$1" || exit 1
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/sdk-notices/run_notices.py \
    "$FROZEN" "$STOCK_OUT" "$BUILD" "$1"
```

The runner imports the shared SDK policy test, applies the notification variant to its private temporary sources, then checks the whole candidate through Kotlin, Java, D8 and stock Veridex. Running `sdk-policy/test.py` directly still builds the baseline with its own pinned inventory and hashes. No command-line switch selects alternative checks.

## What can be dismissed

The non-exported receiver accepts one explicit Boolean action with exactly three extras. It checks both factory inputs and delivered extras. Only Boolean true with a matching string key and integer ID can write a preference and cancel its associated notification. The factory retains a unique identifier, an explicit component and immutable, one-shot pending intents.

| Source of prompt | ID | Local key |
| --- | --- | --- |
| Power exemption | 7 | Existing power dismissal key |
| Contacts sync | 8 | `do_not_show_notification_8` |
| Background data exemption | 11 | Existing background data dismissal key |
| Missing RCS permissions | 14 | `do_not_show_notification_14` |
| Missing post-notifications permission | Allocated from 10000 | `do_not_show_notification_9` plus exact role-checked caller package |

The last mapping uses the same synchronized allocator, moving its table into the receiver so a broadcast need not initialize a Binder endpoint. A missing or mismatched package-to-ID entry rejects the action. Dynamic actions can stop working after a process restart until the matching mapping exists again. This experiment has no durable replay tracking. It depends on Android enforcing one-shot, immutable delivery and receiver privacy.

## One-way integrity notice

The source audit checks both the incoming overlay and the effective app for the expected factory and helper call sites. It checks the unchanged notification manager, client wrapper and one-way AIDL declaration. The sole package-state action factory consumer belonged to the unsupported integrity notification. Removing that branch also removes the editor, settings intent and suppression action.

The handler retains the existing single-package caller validation and second package UID check on **every** request. A valid caller can only cause a fixed local warning once per process that this profile cannot present that notification. The untrusted `isBlocked` value is never used. No verdict is inferred, no app details are logged, and no notification setting is queried or changed. One-way Binder cannot return an unsupported status to the caller. The lack of a user-facing notice remains a limitation.

## Test scope

* The receiver compiles with SDK 36 and local declarations derived from the actual app and notification constants. A JVM harness runs the transformed receiver and factory with synthetic Android and app collaborators. It accepts six deliveries across five paths and rejects 33 invalid or stale broadcasts and two invalid factory calls. The fake pending-intent factory checks creation flags, component and identifier. Android dispatch, parcel decoding, persistence and cancellation on a device remain untested.
* A Kotlin fixture runs the transformed handler and the actual caller-check excerpt against synthetic package-manager and Binder identities. It checks missing, shared, mismatched and disabled identities, changed UID resolution and both Boolean inputs. It also checks that repeated calls retain the caller gate.
* The companion's own DEX drops from six to two types absent from the public API 36 jar. The remaining types are `GmsCompat` and `AppInfoExt`. This variant pins 407 SDK and 177 invalid links on the partial Veridex classpath. These are reference counts, not evidence that the complete app can compile with only the public SDK or work at runtime.
