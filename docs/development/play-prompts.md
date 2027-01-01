# Play Store confirmations on tiro

## Evidence and scope

The signed target files for the installed LineageOS 23.2 build and the phone's system PackageInstaller APK matched byte for byte. Android signature verification passed. The compiled manifest declares com.android.packageinstaller, target SDK 36 and the exported handlers below. Read-only Owner queries from ADB resolved the three confirmation actions to InstallStart and the package URI uninstall action to UninstallerActivity. The phone reports a privileged system installer. Shell visibility does not prove companion visibility or session delivery.

| Pending user action | Nested intent from the platform | Required handler |
| --- | --- | --- |
| CONFIRM_INSTALL | Installer package and session ID only, sealed and committed | InstallStart |
| CONFIRM_PRE_APPROVAL | Same fields, preapproval requested and uncommitted | InstallStart |
| CONFIRM_DEVELOPER_VERIFICATION | Session ID on the requesting session, including a child that uses its parent's status receiver | InstallStart |
| UNINSTALL_PACKAGE | Canonical package URI, typed completion callback, no session or package restriction on input | UninstallerActivity |

The review5 `PackageInstallerSession.java` at 3735–3778, 4136–4147 and 6732ff builds these install intents with zero flags. The failure-only developer verification payload adds extras and falls outside the pending-action path. The outer status broadcast carries its own extras and disallows background activity launch. `PackageInstallerService.java` at 1677–1687 and 2331ff sends the uninstall name **outside** the nested intent. `PlayStoreHooks.java` at 155–174 and 207–214 passes a null claimed name for ordinary uninstall. Archive/delete flags, alternate users and additional extras are unsupported. A callback cannot authenticate its origin. The companion retains only its typed completion channel, never calls it, and forwards it only to the system uninstaller for user confirmation. The user's installed app may have a different original installer.

## Identity, visibility and delivery

- `PackageInstallerService.java` at 807–844 and 1181ff checks the installing package against the calling UID for ordinary installers and records source information. `PackageInstallerSession.generateInfoInternal` exposes installer package, installer UID, user, session state and target even when sensitive paths are scrubbed. Use current session ownership. Neither the initiating/originating package nor the installer of an earlier version establishes it.
- Both companion entries start with the Store role check. Before each delivery, recheck caller UID, session ID, current Store installer package and UID, same user, target and state. A missing target (including a multi-package parent), missing session or hidden session fails closed. Developer verification requires sealed and committed state in this port. Session state alone cannot establish a pending developer verification request. The system installer remains responsible for eligibility and consent.
- `PackageInstallerService.shouldFilterSession` checks target visibility for the companion UID. `ComputerEngine.canQueryPackage` uses application visibility for installed targets and `AppsFilterBase.canQueryPackage` for new targets. The staged companion retains the donor's broad QUERY_ALL_PACKAGES declaration. Removing it requires rechecking both cases. No extra permission added.
- Rebuild a fresh intent. Require a single default system match using MATCH_SYSTEM_ONLY and MATCH_DEFAULT_ONLY, an enabled privileged system app and exported enabled concrete activity with matching package and class. Pin the explicit destination. A changed OEM class or alias requires review. The allowlist relies on the ROM's system package trust.
- `IGms2Gca.onPlayStorePendingUserAction` is oneway. The reverse `BinderGca2Gms.startActivityIfVisible` at 79 posts to the Store main thread and waits for a visible activity to launch. Store activity identity matters because the installer checks the calling UID against session ownership in `InstallRepository.kt` and `PackageUtil.kt`. The companion never launches a confirmation on its own identity. The reverse call can still stall if the Store main thread hangs.
- When no Store activity is visible, an immutable notification opens the Store. Its resume hook at `PlayStoreHooks.java` 115–124 requests a revalidated prompt. The memory-only queue holds 32 prompts, newest first. Overflow drops new requests. Process death loses the queue. No promise of automatic retry or successful activity launch.

## Verification

The host run applied the companion transform in a disposable copy, compiled StorePrompt against the local framework with a Store-name constant stub, and ran the Kotlin checks emitted by `pending.py --tests`. Session, package-name and handler tests passed, including wrong UID, alias, wrong class, disabled component and absent privilege. Android reports the existing uninstall action as deprecated. These checks exercise pure predicates only.

The [API 36 fixture](play-prompt-fixture.md) passed resolver and empty session checks on the phone. Production prompts and the hidden privilege bit remain untested from the companion.

For an approved disposable live trial, keep normal Android confirmations enabled and use a throwaway app. Record outcomes without account, package inventory or session identifiers.

1. Check both handler classes and app flags from the companion context. Compare a fresh install and update for session visibility. Cancel each once and verify the installed version stays unchanged. Only approve an actual test installation separately.
2. Check ordinary uninstall cancellation leaves the test app installed and the Store UI recovers. Check confirmed removal only on a disposable app with approval. Verify package state independently of Store UI because the hook simulates status transitions.
3. Background the Store before confirmation. Verify notification tap resumes Store and opens one matching prompt. Abandon a queued session and verify it cannot reopen. Repeat after a process restart and with notifications disabled. Check for stalls and duplicate prompts.
4. Where the system naturally requests preapproval or developer verification, confirm the owner, state and visible system UI. Record unavailable paths as untested. Never manufacture a verification response or suppress an installer warning.
