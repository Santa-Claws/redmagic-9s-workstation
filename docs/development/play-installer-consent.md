# Source approval and per-install confirmation on Android 16

**Store 85312740 still cannot request ordinary installs.** The legacy Settings summary can indicate source approval even where the ordinary declaration is absent. A source operation is insufficient evidence of eligibility or user confirmation. Preserve Android's installer and require a separate decision for each eligible installation. This offline test stops before that decision and produces no approval.

## Replay

Run from the repository root with frozen Lineage and the pinned disabled preview tree.

```sh
python3 -IB scripts/play-merge/installer-consent/test.py "$FROZEN" "$TREE" \
    --catalog "$CATALOG" --tools "$TOOLS"
```

Omit both options for synthetic inputs. The optional [historical release verification](play-installer-identity.md) authenticates all seven files and checks the two installer declarations against the fixture. The Java and Kotlin templates run extracted methods with synthetic callers and in-memory state. No Android code from an APK runs. The preview input supplies the [ordinary session fixture](play-ordinary-path.md) with the reviewed session source for its drift checks. The UI branches come from frozen Lineage.

| Check | Observed result |
|---|---|
| 16 Settings comparisons | The legacy potential-source predicate accepts any non-default operation or a recorded request. Its allowed summary checks only MODE_ALLOWED. The feature-flagged detail filter checks the actual request list. |
| 48 combinations of ordinary caller, session and operation | V1 and V2 reject 44 combinations at the declaration or session-owner gate. Only the independent declared source with its own session reaches the source check, once per operation. The Store never reaches that point. |
| Four V2 policy and three installer name checks | The untrusted path checks app installation restrictions and both local and global unknown-source restrictions. It strips a mismatched installer-name extra for the ordinary caller. |
| Initial source check | Default changes to errored in memory. Default and errored require a source decision. Ignored stops. Allowed reaches V1's session confirmation boundary and V2's source-ready result. |
| Eight independent returns from Settings | Both paths re-read the source operation. Only allowed reaches the confirmation boundary. A favorable activity result cannot stand in for approval. V1 also rejects an unrelated request code. |
| Unknown identity | A caller with no package record fails the ordinary entry gates. Isolated anonymous-source branches request separate handling and do not produce approval. |

## Evidence and scope

* In Settings, `AppStateInstallAppsBridge.InstallAppsState` and `InstallUnknownAppsAppDetailScreen.installUnknownAppsFilter` consume different inputs. The replay supplies the legacy permission-index flag and operation directly. It runs the newer lookup against synthetic package information. These are predicate results. They cannot identify the active screen, prove that an undeclared app is listed or establish whether an operation survives package replacement.
* In PackageInstaller, `InstallRepository.performPreInstallChecks` lines 187–195 and 217–228 and `PackageUtil.getPackageNameForUid` keep a single ordinary caller's UID distinct from the session's originating UID. Both in-memory AppOps doubles require the expected UID, package and attribution tag. The tests exclude privileged document and download providers, shared UIDs and trusted sources.
* `PackageInstallerActivity.handleUnknownSources` and `onActivityResult` supply V1 decisions. `InstallRepository.handleUnknownSources` and `reattemptInstall` supply V2 decisions. The harness replaces V1 session initiation and V2 confirmation rendering with terminal markers. It never accepts a prompt. The only modeled operation write permitted is default to errored. Observed modes on return are independent test inputs.
* Actual policies can change after entry. The replay checks the restriction helper in isolation. It does not establish revalidation of changing policies, app identity or session data across UI transitions. A real product needs testing of cancellation, revocation, activity recreation, session replacement, preapproval and updates. Device status remains **Not tested**.

The [version policy](play-config-path.md), [missing installer declaration](play-installer-request.md), [prompt validation](play-prompts.md) and [source storage implications](play-installer-obb.md) remain independent gates. No manifest, installer, permission or phone changes are part of this test.

## After the user returns from Settings

The [installer confirmation replay](../../scripts/play-merge/installer-confirmation/) follows an already eligible synthetic source through the reviewed Android 16 user interfaces. It checks the explicit confirmation, refusal, dismissal and cancellation branches and the server-side session conditions. All 16 legacy and eight newer simulated paths passed. The newer refusal path requested cleanup twice. Neither the retained-session nor immediate-removal simulation reached acceptance after refusal. Live system behavior and Play eligibility remain unverified.
