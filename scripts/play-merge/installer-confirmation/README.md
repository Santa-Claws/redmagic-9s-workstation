# Android 16 installer response replay

From the project root run the following with the reviewed frozen Lineage checkout on Linux. The runner uses its JDK 21 and Kotlin compiler, verifies five source SHA-256 pins, and compiles extracted methods and branches in a temporary directory.

```sh
python3 -IB scripts/play-merge/installer-confirmation/test.py "$FROZEN"
```

The [earlier consent test](../../../docs/development/play-installer-consent.md) covers eligibility through source settings. This test starts at the return from settings for an ordinary, already eligible synthetic source owning a sealed committed session. The reviewed Google Play Store lacks that declaration. This fixture cannot qualify it.

## Expected results

* **16 V1 paths.** Both Settings result codes require reading the source operation. Ignored, errored or default closes the session with a refusal. Allowed reaches a simulated prompt. Only the enabled positive callback marks the session accepted. Disabled then dismissed, explicit refusal, cancellation and plain finish abort.
* **8 V2 paths.** Three blocked source modes yield an aborted stage. Allowed reaches a confirmation stage. Only an explicit install-confirmation response posts the simulated resume message. A canceled result cleans up and an OK result alone sends no decision.
* **Two V2 cleanup calls for the stage-based refusal.** In frozen PackageInstaller, `v2/ui/InstallLaunch.kt` lines 291–300 and 316–338 call cleanup directly and again via the canceled result. The fixture tests both immediate session removal and retention after the first refusal. Neither posts a resume message. The second call may find no session. This does not demonstrate repeated real aborts or a platform defect.
* **Server checks.** The replay rejects simulated ordinary responders and unsealed non-preapproval sessions, ignores a missing session and routes refusal of a committed child to its parent. See frozen `PackageInstallerService.java` lines 1741–1752 and `PackageInstallerSession.java` lines 5463–5489.

## Boundaries

Each template identifies frozen source ranges inline. Android UI state, AppOps, permission enforcement, session lifetime, package identity and callbacks are in-memory doubles. V2 calls the repository synchronously in place of view-model forwarding. Activity rendering, failed retry dispatch, Binder checks, real timing, source revocation after showing the prompt, developer verification and preapproval are outside scope. The resume message is terminal test data. There is no install operation, device connection or approval output.
