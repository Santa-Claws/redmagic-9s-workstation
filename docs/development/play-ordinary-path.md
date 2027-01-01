# Ordinary sources and Store session ownership

**An ordinary updater cannot take over a Store session.** The Store lacks the ordinary declaration. A separate app declaring it still fails the session owner check. The public session transfer API requires a privileged destination and limits transferred APK sessions to updates of the original installer. None of these paths supplies an ordinary Play install.

## Host result

The [offline replay](../../scripts/play-merge/ordinary-path/test.py) runs extracted Android 16 Java V1 and Kotlin V2 decisions over the same synthetic package and session records. The authenticated mode first verifies the historical seven-file Store 85312740 release and its two relevant permission names using the [existing offline verifier](play-installer-identity.md). Both modes passed all 12 caller and session combinations plus eight isolated transfer checks.

| Caller launching the system confirmation | Current session owner | Result before source settings or confirmation |
|---|---|---|
| Reviewed Store | Store | Owner matches. Ordinary declaration missing. |
| Separate ordinary source with its own declaration | Store | Declaration present. Owner mismatch. |
| Reviewed Store | Separate source | Both tests fail. |
| Separate ordinary source with its own declaration | Same separate source | Both tests pass. Further Android checks remain mandatory. |
| Undeclared third caller, unknown UID or missing session | Any applicable case | Rejected. |

The harness uses ordinary nonprivileged callers with distinct UIDs and a valid session ID in the launch request. Neither caller is a documents manager or system download provider. It tests session installs only. It does not fabricate an alternative originating UID, trust unverified attribution, execute APK code, issue intents, create sessions or grant permissions. The positive control models a separate source using its own declared permission. It cannot establish real-world eligibility or show a dialog.

## Why delegation stops

Paths below are relative to frozen `frameworks/base`.

* `packages/PackageInstaller/src/com/android/packageinstaller/InstallStart.java` lines 66–83 forward the original launch identity into V2 when selected. Lines 172–190, 274–294 and 346–356 check the V1 declaration and current session owner. The replay compiles those Java decisions plus the target-SDK lookup in `PackageUtil.java` 324–339. The selection at 416–440 depends on version, device type and feature state. The host tests both.
* `v2/model/InstallRepository.kt` around 159–285 checks the launching UID against the session owner separately from the originating UID's permission request. The replay checks the pinned call sites and executes the Kotlin functions in `v2/model/PackageUtil.kt` 85–99 and 167–235. The harness combines their predicates for the ordinary scenario above. A [reverse call to a visible Store activity](play-prompts.md) preserves Store ownership but leaves the declaration missing.
* `services/core/java/com/android/server/pm/PackageInstallerSession.java` 2848–2858 checks the transfer destination's actual `INSTALL_PACKAGES` permission. Merely requesting that permission is insufficient. Lines 2587–2596 check that privilege again for transferred commits and reject ordinary commits after a transfer. During APK validation at 4674–4681, a changed installer UID requires the target to equal the original installer package. That excludes unrelated app installations. The harness tests those three branches independently with fabricated inputs, including a changed-owner record that cannot result from the denied ordinary transfer. It checks that each fragment occurs unchanged in overlay5. It does not simulate a successful transfer or validate all surrounding checks.

## Recommended design

Keep the current Store ineligible to initiate installs. For a user who chooses an independent distribution source, let that source present its own catalog, independently authenticate its packages, and create, own and cancel its own transactions. Never accept APKs, sessions, prompts or commands from the Store on its behalf. Keep the separate source optional and require user choice of source and target, Android's source AppOp, device policy, signer and version checks, and fresh system confirmation for each install. Reject preapproval, silence, ownership changes and ambiguous attribution. Respect the [additional declaration and storage effects](play-request-declaration.md). If those effects are unacceptable, leave the source disabled.

This independent distribution path does not fulfill the Play Store objective. An ordinary Play path still needs a reviewed publisher release declaring its own request and a [compatibility review](play-update-policy.md). No source has been selected or installed. The host did not test actual delivery, revocation, device policy, UI or user consent.

## Reproduce both checks

Use a frozen Android checkout with the existing JDK 21 and Kotlin compiler, the reviewed overlay5 tree and the trusted private inputs described in [the compiled declaration test](play-request-declaration.md). The two commands below run from the public repository. The second can also run without both optional arguments to use the recorded manifest projection alone.

```sh
TOOLS="$OUT/host/linux-x86/bin"
FRAMEWORK="$OUT/soong/.intermediates/frameworks/base/framework-minus-apex/android_common/jarjar/framework.jar"
python3 -IB scripts/play-merge/request-declaration/test.py "$FROZEN" "$TREE" "$FRAMEWORK" \
  --catalog "$PRIVATE_CATALOG" --tools "$TOOLS" --jar "$OUT/host/linux-x86/framework/apksigner.jar"
python3 -IB scripts/play-merge/ordinary-path/test.py "$FROZEN" "$TREE" \
  --catalog "$PRIVATE_CATALOG" --tools "$TOOLS"
```
