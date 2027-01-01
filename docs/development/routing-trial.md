# Owner routing trial for an established connection

The [live trial](app-routing-session.md#redmagic-results) used this sampler and classification with Route Check v5 kept visible in picture-in-picture.

**Offline tested only.** The [earlier Owner trial](app-routing.md) used fresh connections. This observer pairs the existing [one-connection probe](app-routing-session.md) with read-only ADB samples of the test UID's saved Lineage policy. It can flag continuing traffic after a restriction. The observer never installs an app, changes a switch, edits VPN configuration, reads a screen or requests root.

## Which controls to use

* For Direct, exclude the app in [Tailscale split tunneling](https://tailscale.com/docs/features/client/android-app-split-tunneling). For VPN, include it. A tunnel to a laptop alone does not supply internet egress. Check [exit node selection](https://tailscale.com/docs/features/exit-nodes) separately. The [Android per-app VPN API](https://developer.android.com/develop/connectivity/vpn#per-app) is client-controlled. A saved UID mask alone cannot tell those two routes apart.
* For Blocked, turn off the app's master network switch. For an optional VPN requirement, leave network access and VPN data on, and turn off Wi-Fi and cellular for that UID. [Lineage Settings](https://github.com/LineageOS/android_packages_apps_Settings/blob/252409ee930c9f002fe63f7abc339cb61897e63a/src/com/android/settings/datausage/AppDataUsage.java) sets individual bits. [NetworkPolicyManager](https://github.com/LineageOS/android_frameworks_base/blob/9267ac4a5fd7a2480466c486f956b5c1698b147d/core/java/android/net/NetworkPolicyManager.java) defines the VPN lockdown combination. It does not pin a VPN provider or exit. Disabling VPN data is a separate restriction.
* For LAN restrictions, the frozen [ConnectivityCompatChanges](https://github.com/LineageOS/android_packages_modules_Connectivity/blob/c9f3e7795256bd4a3f99d02e604e24fd1552c2b3/framework/src/android/net/connectivity/ConnectivityCompatChanges.java) marks RESTRICT_LOCAL_NETWORK disabled. [PermissionMonitor](https://github.com/LineageOS/android_packages_modules_Connectivity/blob/c9f3e7795256bd4a3f99d02e604e24fd1552c2b3/service/src/com/android/server/connectivity/PermissionMonitor.java) checks compatibility and platform support before consulting Nearby Wi-Fi Devices. [Android's LAN guidance](https://developer.android.com/privacy-and-security/local-network-permission) identifies Android 16's opt-in as a deprecated test path. Denying Nearby alone is unreliable here. Leave a production LAN switch unavailable pending a physical LAN test. A tailnet peer is not that test.

Check the [UID lifecycle findings](app-routing-lifecycle.md) before cleanup. Restore the exact network settings while the test package still owns its UID and verify the effective policy before uninstall.

## Procedure for an approved trial

Use the laptop directly attached to the phone over USB. Keep the control connection independent of the phone VPN. The only supported app is the freshly verified disposable **Tiro Route Check** in Owner. Do not run against personal apps. The device checks identify a family and package name without checking hardware authenticity or signing keys. Record its original Settings and Tailscale entries privately. Avoid reinstalling or updating anything during the trial.

From the repository root replace ID with the local ADB transport number. The status command only samples the saved policy. It needs no listener.

```sh
python3 -IB scripts/privacy/routing-trial/trial.py ID status
```

1. For a session, follow the [existing safeguards](app-routing-session.md). Keep the laptop address and phone address private, avoid overlapping routes, require inclusion in the VPN, and leave firewalls unchanged. Start a fresh probe process without extras. Open **Connected session**, skip **Run once**. Have App info → Wi-Fi & mobile data for the probe available in Recents.
2. Substitute `control` for `status` in a private interactive terminal. The runner starts the existing one-shot listener on the laptop's specified tailnet IPv4, TCP 43871. Do not start another copy. Enter laptop then phone tailnet addresses at the hidden prompts. When ready, start the session on the phone. Require 45 echoes on the laptop and 45 replies on the phone. Repeat a control with the same app switching as the trial to check suspension.
3. Only if approved, repeat with `block` instead of `control`. Wait for the runner's prompt after five echoes, then manually turn off **Allow network access** for the disposable app. Leave the switch off until asked to restore it. For a separate `vpn-off` trial, change only **VPN data** when prompted. This variant requires initially unrestricted transports. Never change the phone VPN or unrelated apps during these tests.
4. Restore the one switch to ON when prompted. The runner checks the original UID and full mask twice. Repeat the unchanged control and recheck the original settings. If interrupted, USB disconnects or any check fails, manually restore and verify before doing anything else. No automatic rollback is possible for manual edits. The frozen [netpolicy shell](https://github.com/LineageOS/android_frameworks_base/blob/9267ac4a5fd7a2480466c486f956b5c1698b147d/services/core/java/com/android/server/net/NetworkPolicyManagerShellCommand.java) lacks individual transport-bit editors. Its Data Saver operations can replace the entire mask.

## Interpretation and limits

The [Lineage service](https://github.com/LineageOS/android_frameworks_base/blob/9267ac4a5fd7a2480466c486f956b5c1698b147d/services/core/java/com/android/server/net/NetworkPolicyManagerService.java) removes zero-valued policies. The shell helper requires a complete UID policy dump section and an unshared, third-party Owner app on enforcing tiro 23.2. Only its numeric UID and mask cross ADB to the host process. Neither is printed by the runner. Avoid invoking the shell helper directly. ADB sampling and laptop-side echo output are timed with a host monotonic clock. Polling is approximate, typically every two echoes. Timestamping records output arrival and completion of a policy read, with scheduling and USB latency.

Two or more listener echoes between sampled restrictions merit investigation. One can be in flight. No echoes cannot prove a kill switch. Check phone counts as the laptop records sends, without knowing whether Android received replies. Missing baseline, a late first restriction after listener exit, too few samples or a failed control are inconclusive. Sleep, background suspension, process death and listener timeouts can interrupt a socket independently of policy. Return codes are 0 for a completed observation, 1 for a runner or restoration error, 2 for inconclusive and 3 for continuing echoes. A completed observation is never a general security pass.

This measures a policy change on one TCP flow while the VPN stays up. It cannot establish behavior during actual tunnel or exit loss, public egress, DNS, IPv6, UDP, delegated traffic, physical LAN or a separate Linux UID. Keep those as separate acceptance tests.

## Host checks

`python3 -IB scripts/privacy/routing-trial/test.py` passed 15 tests with synthetic shell fixtures, mocked ADB and simulated listener output. Cases cover redaction, missing or partial dumps, identity and transport rejection, mask preservation, restoration, late transitions and a full mocked observation. No device, listener, actual network or policy change was used for these checks.
