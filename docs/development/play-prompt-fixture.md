# API 36 installer resolver and empty-session probe

The fixture is a self-targeting Android instrumentation test for the [Store prompt policy](play-prompts.md). Building it is an offline host operation. Running it requires installing a temporary test package. It contains no activities, receivers, services or providers and requests no permissions. The only package in its visibility declaration is `com.android.packageinstaller`.

## Host build

Use the frozen Lineage tree, its matching build output and a fresh private destination outside the checkout.

```sh
scripts/play-merge/prompt-fixture/build.sh "$FROZEN" "$OUT" "$DEST"
```

The build uses public API 36 stubs, extracts the pure checks from `Pending.kt.in`, compiles Kotlin, signs with a new disposable key and removes that private key on normal exit. It checks alignment, signature and manifest structure. Review the generated `Runner.kt`, `manifest.txt`, `verify.txt` and `SHA256SUMS` next to `prompt.apk`. Each build has a different signer. Never sign this probe with a ROM key.

The fixture compiled locally. The APK passed signature and alignment checks. The compiled manifest showed the expected single query, self-targeting instrumentation, test-only flag, disabled backup and no permission declarations.

## Single Owner device result

On the API 36 RedMagic running the December 25 LineageOS build, all four resolver checks passed. The installer authority proxy passed. The runner rejected the uncommitted session for both paths and confirmed the empty session was removed. Instrumentation returned code `-1`. The installed fixture matched the tested APK, and removal was verified. SELinux stayed enforcing. The system installer APK also matched the installer in the signed target files for the installed release. This covers only the resolver and empty session cases described below.

## Reviewed run

Target only the intended unlocked API 36 Owner device. Confirm the fixture package is absent before installation. Stop on a collision, a device policy restriction or an unexpected prompt. The following commands are for the operator after review. The build script contains no device commands.

```sh
cd "$DEST"
sha256sum -c SHA256SUMS
adb -s "$DEVICE" shell pm path --user 0 org.redmagicworkstation.promptfixture
# Proceed only after confirming absence.
adb -s "$DEVICE" install --user 0 -t prompt.apk
adb -s "$DEVICE" shell am instrument --user 0 -w org.redmagicworkstation.promptfixture/.Runner
```

After the run, remove only the test package installed in this trial. Verify the package is absent again.

```sh
adb -s "$DEVICE" shell pm uninstall --user 0 org.redmagicworkstation.promptfixture
adb -s "$DEVICE" shell pm path --user 0 org.redmagicworkstation.promptfixture
```

Expect instrument result code `-1`, `installer_authority=proxy_pass`, a pass for each of the four actions, `reject_uncommitted=pass` and `abandon=removed`. Shell exit status alone is insufficient. A caught failure reports code 0 with phase and exception class only. If the process dies or cleanup fails, record cancellation as unverified. Do not enumerate or abandon unrelated sessions.

## Meaning of a pass

- Resolver tests use fresh package-restricted intents with the same actions, zero intent flags and default/system-only query flags as the companion. For uninstall the probe supplies only its own package URI. It never starts an activity, supplies a callback or requests any uninstall. It requires one enabled, exported, non-alias handler matching the expected package and concrete class.
- The production handler predicate checks a hidden privileged-app bit. Public Android APIs expose system status and permission holdings. The fixture renames that predicate argument to `authorityProxy` and passes the result of checking INSTALL_PACKAGES and DELETE_PACKAGES on the installer while checking both are denied to itself. Neither permission is requested. This proxy cannot establish the hidden bit, signing identity or platform trust chain. The production policy is unchanged.
- The fixture creates a single empty full-install session targeting itself. It never opens the session for writing, commits, requests preapproval or sends status callbacks. It checks the returned ID, installer UID and package, user and target against its own identity. The production session predicate receives a simulated positive role match and must reject both confirmation and preapproval because the real session is uncommitted, unsealed and lacks preapproval. A finally block calls abandon on that ID and checks for removal for up to five seconds.
- Session abandonment verifies cancellation of an empty owned session. User cancellation, actual installs and uninstalls, verification eligibility, cross-UID visibility, Store authorization, Binder identity, notification delivery and foreground activity launch remain outside this probe. A device may deny session creation. Record that outcome and preserve existing settings.
