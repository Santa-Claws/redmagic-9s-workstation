# SDK identity on Android 16 Binder

The host build and three live checks on the RedMagic passed. These two disposable apps use the exact pinned [SdkIdentity source](../../scripts/play-merge/sdk-identity/SdkIdentity.java.in). Neither installs a companion, enables a role, requests permissions, accesses user content, or sends network traffic.

The follow-up [provider trial](play-sdk-provider.md) checks caller binding and request validation across a ContentProvider boundary.

## Offline check

From the repository root, with `FROZEN` pointing to the reviewed LineageOS 23.2 checkout, run

```sh
python3 -IB scripts/play-merge/sdk-identity-trial/build.py "$FROZEN"
```

This uses the checkout's JDK 21, public SDK 36, D8 from prebuilts/r8, aapt2 and zipalign. It checks both compiled manifests, APK contents and DEX class markers. To retain the unsigned outputs add `--out "$OUT"` with a new private directory outside the repo.

## Device results

On the RedMagic 9S Pro running the December 25 Android 16 build, the paired apps produced three fresh passes across two clean installations, including a cold restart of both packages. One additional restart was stopped at PENDING before it reported a result. That attempt is excluded. The repeat used bounded polling through completion. A launch status alone does not establish a pass.

The phone was unlocked in Owner. We verified both installed APKs against the disposable signed inputs, removed the matching trial packages and confirmed their absence. SELinux stayed enforcing. No app permissions or root grants were added. The test ran independently of any real Google packages.

## Replay on a clean, disposable API 36 emulator

Confirm the emulator serial, unlocked user 0 and absence of both trial packages first. Use an unrelated disposable keystore with a single signing key for both APKs. Do not reuse ROM or production keys. The following Bash commands assume `OUT`, `FROZEN`, `TRIAL_KS` and `AVD_SERIAL` have been set. Stop on any failure. Use the interactive passphrase prompt.

```bash
set -euo pipefail
signer="$FROZEN/prebuilts/sdk/tools/linux/bin/apksigner"
for kind in receiver client; do
    "$signer" sign --ks "$TRIAL_KS" --v4-signing-enabled false \
        --out "$OUT/$kind.apk" "$OUT/$kind-unsigned.apk"
    "$signer" verify "$OUT/$kind.apk"
done
base=org.redmagicworkstation.bindtrial
component="$base.client/$base.Run"
avd=(adb -s "${AVD_SERIAL:?}")
"${avd[@]}" install -R --user 0 "$OUT/receiver.apk"
"${avd[@]}" install -R --user 0 "$OUT/client.apk"
"${avd[@]}" shell am start -W --user 0 -n "$component" -a "$base.RUN"
sleep 13
"${avd[@]}" shell dumpsys activity "$component" | grep 'BINDER_TRIAL '
```

Read the foreground activity if the system suppresses custom dump output. Accept only a fresh `BINDER_TRIAL PASS`. On completion or failure discard the emulator, or uninstall just the packages installed by this test with `adb -s "$AVD_SERIAL" uninstall org.redmagicworkstation.bindtrial.client` and the same command ending in `.receiver`.

## What a pass covers

- The client launches explicitly and checks the receiver's signing relationship and distinct UID. Each package declares only its peer in queries. The receiver exports one bound probe, which accepts fixed synchronous checks and returns one boolean. The isolated challenge accepts only isolated callers. Ordinary checks require the paired client UID and matching signing relationship.
- The cross-package check resolves the ordinary client with and without an expected name. It rejects a mismatched name and both role requests. Clearing Binder identity must cause denial and restoring it must restore the positive result.
- A private sibling process checks that an actual same-UID transaction from a different PID is rejected. A second private service in an isolated process forwards a fixed, separate transaction to the receiver. Both ends check isolation before counting denial. Neither test accepts a transport failure as a successful rejection.
- Only fixed status labels are displayed. The activity releases bindings on completion, destruction or a 12-second main-loop deadline. This deadline cannot forcibly interrupt a blocked Binder call. A timeout, unavailable binding, blocked isolated IPC or any other failure is inconclusive and requires investigation without relaxing policy.

The trial does not establish Google signer eligibility, hidden shared UID behavior, other-user isolation, or support for real Play sessions. The deliberate same-signer pairing is a fixture guard, independent of the helper's untrusted-client checks.
