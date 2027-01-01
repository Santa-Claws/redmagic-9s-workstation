# Comparing compatibility policy without trusting a Binder payload

**Host experiment only.** The [SDK Binder experiment](play-sdk-config.md) still refuses to start a Play session. No caller can supply a policy object. No rule in this test is installed or published by the framework.

The experiment answers a narrow question. Can a build produce a local copy of the reviewed configuration, without accepting arbitrary class names, permission exceptions or executable code from another process at runtime? The pinned configuration can be reproduced at build time. Which behavior to ship still needs a separate decision.

## Run on either disabled build

Use the same paths as the [SDK protocol replay](play-sdk-core.md). Set `BUILD` to the private output of the revision 6 or revision 7 joint build. The scratch directory must be private.

```sh
set -eu
TMPDIR="$SCRATCH" python3 -IB scripts/play-merge/local-policy/replay.py \
    "$FROZEN" "$STOCK_OUT" "$BUILD"
```

The runner checks the overlay against the stock tree, validates the framework classes and tools, and runs the pinned parser on configuration 170 for app version 1009. The emitter accepts the reviewed data types and simple literals. The exact generated source must match its digest before compilation. The Java 21 compiler uses the Android system modules and platform classes. Neither the host collection implementations nor the method-name fixtures are on that compiler path.

Both revisions produced the same class and the same API 36 DEX. The comparator runs the platform-compiled class on the host and checks where the VM loaded it from. It uses host stand-ins for Android classes. D8 and TraceReferences separately check the DEX against the public SDK and the three internal policy types. These checks do not exercise ART, Binder or the behavior of any Google app. All generated output stays in a temporary directory.

## Review findings

- The two numeric ceilings are unchanged at 245099999 for Core and 84459999 for Store. They describe the reviewed configuration. They do not authorize installing any package.
- Each request constructs a new model. The comparison covers 27 Boolean flags in 17 namespaces, two Gservices strings, 105 stub entries across 34 classes, a default rule and five component directives. Mutating one model leaves a second model and the next read unchanged. Eleven deliberately altered models failed comparison. Seven invalid target strings were rejected. Package strings alone do not establish identity.
- The self-permission map, derived self-permission set and service broker exception table stay empty, including when the source contains entries. Existing Android permission checks remain in force.
- The 105 rows include 27 void responses, 41 null or empty responses, 16 Booleans, nine integers, two strings, one exception and nine default responses. The source hook in `GmsHooks.interceptException` can turn a matching security exception into a synthetic result. A void response can hide a failed operation, for example placing a call or granting USB access. The underlying action remains denied. Other rows can hide supervision, user restrictions or security state. An empty permission table alone is insufficient.
- Flag, default and component rules also need review. Examples include account settings, update handling, passkeys and advanced protection. Keep the whole model disconnected, including these fields. A digest proves repeatability of this input and says nothing about whether an individual behavior is appropriate.

## Conditions for an integration test

Start with an empty allowlist of behaviors and compare real failures on a disposable target. Review each proposed exception against its exact signature, effects and Android version. Retain normal denials whenever possible. Authenticate the installed provider, calling process and installed package pair independently. Keep a missing, stale or unsupported policy fatal to session creation. Do not package the host comparator, parser stand-ins, generated model or method fixtures with any app.
