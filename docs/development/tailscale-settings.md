# Open Tailscale settings from App info

**Experimental.** The combined Settings APK builds. The Android destination has worked on a RedMagic 9S Pro. The new Settings row itself still needs an on-device test.

## Using the shortcut

1. Open Settings → Apps → the app → Wi-Fi & mobile data → **Open Tailscale settings**.
2. Choose **App split tunneling**. Read the [list heading](https://github.com/tailscale/tailscale-android/blob/a160125fdda6341ee68e7f37eda820282f31a538/android/src/main/java/com/tailscale/ipn/ui/view/SplitTunnelAppPickerView.kt#L127-L185). [Switching modes](https://github.com/tailscale/tailscale-android/blob/a160125fdda6341ee68e7f37eda820282f31a538/android/src/main/java/com/tailscale/ipn/App.kt#L783-L808) clears the selection and restarts the VPN.
3. Use the table below. After your last tap, wait a second before leaving and reopen to verify. The [picker](https://github.com/tailscale/tailscale-android/blob/a160125fdda6341ee68e7f37eda820282f31a538/android/src/main/java/com/tailscale/ipn/ui/viewModel/SplitTunnelAppPickerViewModel.kt#L66-L89) delays saving for 500 ms.

| Current mode | Use Tailscale routes | Bypass Tailscale |
| --- | --- | --- |
| Included apps | Check the app | Uncheck it and keep at least one other app included |
| Excluded apps | Uncheck the app | Check the app |

**An empty Included list can send every app through Tailscale for matching routes.** The [client](https://github.com/tailscale/tailscale-android/blob/a160125fdda6341ee68e7f37eda820282f31a538/android/src/main/java/com/tailscale/ipn/IPNService.kt#L204-L276) makes no allow-list calls in that case. The [Android builder](https://github.com/LineageOS/android_frameworks_base/blob/9267ac4a5fd7a2480466c486f956b5c1698b147d/core/java/android/net/VpnService.java#L791-L823) and [Lineage VPN service](https://github.com/LineageOS/android_frameworks_base/blob/9267ac4a5fd7a2480466c486f956b5c1698b147d/services/core/java/com/android/server/connectivity/Vpn.java#L1967-L1999) default to all user UIDs. Managed lists and built-in exclusions can also affect membership. Check [Lineage access rules and actual routing](app-routing.md) separately. A VPN requirement may block an excluded app.

Opening the link does not expose the chosen app to Tailscale in an intent extra or URI. It does not read membership or change DNS, access policy, routing or an exit node. Tailscale displays its own settings. Select the app there. The existing Android VPN shortcut remains available independently.

[Tailscale split tunneling](https://tailscale.com/docs/features/client/android-app-split-tunneling) chooses which apps participate, including DNS behavior. [Android VPN routing](https://developer.android.com/develop/connectivity/vpn#per-app) can leave public traffic outside a private network. Check [exit node selection](https://tailscale.com/docs/features/exit-nodes?tab=android) separately. A shortcut gives no kill switch or LAN isolation guarantee. See the [connected tests](app-routing.md#connected-tailscale-trial) before choosing policy.

## What can open

The [helper](../../scripts/privacy/tailscale-link/TiroTailscale.java) appears only for an ordinary Owner app UID with Internet permission when the unlocked user can configure VPNs. It skips Tailscale's own UID. The XML defaults to hidden, nonpersistent and excluded from search. No package is added to the system image.

The target is the enabled Owner package `com.tailscale.ipn` at version code 299575270 or higher. Android must recognize the SHA-256 certificate pinned in the source, including Android-verified signing history. The reviewed universal 1.106.7 APK had SHA-256 `de7e58c3c3fbda418580a9048a5d4e12edebf57990ac2c2aa44ddc78f3109463`. This is a certificate and minimum-version check at runtime. Later versions may change navigation. Other distribution keys may leave the row hidden.

The package must resolve `ACTION_VIEW` on [tailscale://navigate/settings](https://github.com/tailscale/tailscale-android/blob/a160125fdda6341ee68e7f37eda820282f31a538/android/src/main/java/com/tailscale/ipn/ui/util/DeepLinkNavigator.kt#L26-L65) to its own exported, enabled MainActivity. The helper repeats destination checks on tap and uses that explicit package and class. It sends no extras or URI grants. Failure hides the row and never starts a chooser. Checking the package and dispatching the intent are separate Android operations. Keeping the intent constant and free of personal data limits the impact of a replacement race.

## Build and verify

Start with the [Owner staging steps](owner-settings.md). Use the Nubia staging tree containing the network summary. Keep the checkout and installed phone unchanged during staging.

```sh
t=scripts/privacy/tailscale-link
python3 -IB "$t/test.py" "$ANDROID"
python3 -IB "$t/stage.py" "$work/Settings" "$work/tailscale"
```

For an optional offline check, pass the Tailscale Android source root at `a160125fdda6341ee68e7f37eda820282f31a538` as a second argument to `test.py`. This verifies source hashes and checks the picker, save delay, mode reset and Android UID selection branches as text. It does not run Kotlin or observe traffic.

Inspect both overlay directories. Merge their files onto a disposable copy of the Nubia Settings staging tree. They change distinct files. Build Settings using the target's Android 16 dependencies with the source and resource lists regenerated. A cached build graph that predates the new files may omit them. Compare the aligned result to the previously verified signed routing APK using the target's host tools.

```sh
python3 -IB "$t/verify_apk.py" "$PREVIOUS" "$CANDIDATE" --tools "$TOOLS"
```

On 2027-01-01 the pinned API 36 compile, two source drift checks, 27 bind and tap refusals, recycled preference, two launch failures and two successful launches passed on the host. Certificate responses are simulated in that test. A separate on-device test launched the fixed URI with the explicit package and component. The phone showed Settings and App split tunneling, then returned Home without configuration changes.

The unsigned combined APK preserved all 26,137 old class definitions and added five Owner and two shortcut definitions. The only new external DEX type was `java.util.HexFormat`. The linked manifest, file inventory and Nubia layout matched. App info added three rows, data usage added one and the resource table added 18 names, including the warning about write access to contacts. The previous build without this warning added 17. These are structural checks. They do not prove method equivalence or APK authenticity. Verify signatures, confirm the installed baseline and retain the prior signed update before deployment. To drop the shortcut from a build, omit the four-file overlay. To roll back an installed update, restore the verified previous same-signer Settings update without clearing Settings data.

For a new build with just the updated [Owner summaries](owner-settings.md) and the shortcut, expect 20 new names over routing alone. The combined build with saved policy, route and VPN summaries has its own [comparison table](../../scripts/privacy/default-network/README.md).
