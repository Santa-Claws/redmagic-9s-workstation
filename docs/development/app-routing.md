# Per-app routing in Owner

[Route Check v4](route-prefix-check.md) measured **partial coverage for both IPv4 and IPv6** on two RedMagic visits. The default network was an unblocked VPN. A VPN indicator alone cannot confirm full-tunnel routing or reveal which packets can leave outside the tunnel.

**Decision** — Use the VPN client's split tunneling for route selection and existing LineageOS controls for access restrictions. Keep unconfigured apps on their current settings. Start with Instagram as the sole candidate for a custom rule. No extra VPN firewall, root daemon or framework patch is planned. All combinations below require device testing.

The [UID reuse test](app-routing-lifecycle.md) reproduced a stale VPN requirement in a host model. Clear any temporary test policy before deleting its test app. Keep existing protections on daily apps.

After a full Instagram reinstall, review its settings again before first launch. Android can allocate a different UID. Check the VPN client’s app list too. In [eleven host tests](network-reuse.md), stale network rules could also reach an unrelated app after a failed policy save and a restart. An old UID is never sufficient evidence for changing a rule.

## What Android reports for this app

The [optional Settings row](../../scripts/privacy/default-network/) shows **Current default network** on the app’s data usage page. This is separate from the configured access switches. A VPN default can coexist with a direct route for some destinations, and an app can be blocked even if a VPN is selected. A missing report leaves the route unknown. Android can report a blocked default, but absence of that signal cannot prove connectivity. No client name, addresses, network identifiers or connection history are shown.

When Android identifies a VPN, the row reports unicast default routes for IPv4, IPv6, both or neither. It leaves the coverage unknown until Android supplies link properties. **Blocked** takes precedence. A default route can still have destination exceptions, and a VPN without a default route can carry specific destinations. The row reads no packet contents and sends no traffic.

The host overlay now uses the [same coverage evaluation as Route Check](route-prefix-check.md). A more specific exclusion can leave a gap in a /0. Several forwarding routes can cover a whole family. Conflicting winners are labeled separately. The row can add two policy hints when Android reports a VPN and supplies its routes.

* **VPN data off with Wi-Fi or mobile data allowed.** Android can still select a VPN. If you want Direct, check the VPN client’s app exclusions.
* **VPN required with no confirmed full coverage in either family.** Internet access may be limited. Check the VPN’s routes and exit node. A host route to one destination can still work.

Hints use the same saved policy snapshot as the switches, refreshed on resume and switch updates. Reopen the page after external policy changes. Master block, all transports disabled, missing Internet permission and uncertain network reports suppress both hints. A saved policy does not prove enforcement.

When Android reports a VPN requirement as a cause of blocking the current default, the row suggests checking the VPN connection and app inclusion. Other positive block reports remain generic. An app excluded from a VPN may still be blocked by a VPN requirement. The row never infers a reason from a missing network.

The helper passed 231 host checks with simulated callbacks, including all 32 policy combinations on a VPN with specific routes. The unsigned build passed six APK comparisons. Live hint and block reason verification remains pending. Compare inclusion, exclusion, loss and reconnection with an independent app’s default network report. Confirm the callback is released when the page closes. Viewing the row changes no policy.

On the RedMagic running LineageOS 23.2, [Route Check v2](../../modules/route-check/) reported VPN and unblocked on two foreground visits. The independent active-network samples agreed. Android’s VPN ranges included the test UID, and the UID had a zero policy mask. The reported VPN had **neither an IPv4 nor an IPv6 unicast default route**. This fits split routing. It does not establish where any individual packet went. The callback became inactive at Home. No active probes ran, no settings were changed, and the test app was removed.

## Available controls

In App info → Wi-Fi & mobile data, inspect network access, cellular, Wi-Fi, VPN and background controls. Labels can vary. The frozen [Settings code](https://github.com/LineageOS/android_packages_apps_Settings/blob/252409ee930c9f002fe63f7abc339cb61897e63a/src/com/android/settings/datausage/AppDataUsage.java) maps the switches to UID restrictions. The background option alone only targets metered background traffic.

| Desired mode | VPN client | LineageOS app controls | Expected behavior |
|---|---|---|---|
| Direct | Exclude the app or leave it outside a [nonempty inclusion list](tailscale-settings.md#using-the-shortcut) | Network, cellular and Wi-Fi on. Leave VPN switch at default | Ordinary internet and DNS outside the client. LAN can remain reachable |
| VPN, fallback allowed | Include app and configure routes | Network, cellular, Wi-Fi and VPN on | Client handles configured routes. Direct traffic possible when disconnected or outside those routes |
| VPN, kill switch | Include app and select full internet routing | Network and VPN on, Wi-Fi and cellular off for this app | Lineage requests UID lockdown. Verify all failure cases before using |
| Blocked | Either | Master network access off | Intended to deny network access for the UID. Check local, VPN, Ethernet and delegated requests separately |

Keep previous settings for restoration. The master block disables the transport switches in [AppDataUsage](https://github.com/LineageOS/android_packages_apps_Settings/blob/252409ee930c9f002fe63f7abc339cb61897e63a/src/com/android/settings/datausage/AppDataUsage.java#L336-L358). Enabling access before editing individual switches can expose direct traffic. If even a brief direct connection is unacceptable, leave access blocked. Test the intended VPN configuration with a disposable app first. Treat unknown or mixed states as Custom. Toggling the VPN permission alone cannot select a direct route. Avoid changing device-wide lockdown to implement a single-app preference. Existing global lockdown can prevent excluded apps reaching the internet.

### Why try the built-in kill switch first

The pinned [Lineage policy constants](https://github.com/LineageOS/android_frameworks_base/blob/9267ac4a5fd7a2480466c486f956b5c1698b147d/core/java/android/net/NetworkPolicyManager.java) define lockdown when both cellular and Wi-Fi are rejected and VPN is allowed. [NetworkPolicyManagerService](https://github.com/LineageOS/android_frameworks_base/blob/9267ac4a5fd7a2480466c486f956b5c1698b147d/services/core/java/com/android/server/net/NetworkPolicyManagerService.java) requests setRequireVpnForUids on policy changes and restores it at startup. [ConnectivityManager](https://github.com/LineageOS/android_packages_modules_Connectivity/blob/c9f3e7795256bd4a3f99d02e604e24fd1552c2b3/framework/src/android/net/ConnectivityManager.java) documents asynchronous enforcement. [ConnectivityService](https://github.com/LineageOS/android_packages_modules_Connectivity/blob/c9f3e7795256bd4a3f99d02e604e24fd1552c2b3/service/src/com/android/server/ConnectivityService.java) checks VPN applicability and bypass. Verify the installed module version and behavior.

This condition requires a qualifying VPN. It does not pin a provider, exit node or public IP. A VPN client can forward traffic outside the intended exit. Test loss of the exit while the VPN stays up. If that leaks, leave strict exit mode unavailable.

A VPN default can coexist with failed public connections. The [split-tunnel replay](vpn-partial.md) shows why a missing route can lead to a prohibition before the physical network is tried. Check IPv4 and IPv6 separately. A displayed default alone cannot verify a kill switch.

## Tailscale and Linux

The [optional Tailscale shortcut](tailscale-settings.md) opens the client’s settings from App info. It leaves app membership and Android network rules unchanged.

* [Android VPN](https://developer.android.com/develop/connectivity/vpn) allows one active VPN service in Owner. A second VPN-based firewall would compete with Tailscale. [Tailscale split tunneling](https://tailscale.com/docs/features/client/android-app-split-tunneling) supports either inclusion or exclusion. Its [client code](https://github.com/tailscale/tailscale-android/blob/a160125fdda6341ee68e7f37eda820282f31a538/android/src/main/java/com/tailscale/ipn/IPNService.kt) uses Android package lists. Verify the installed version, compulsory exclusions and DNS handling.
* **Recommended initial setup** — If phone-side Tailscale is wanted, include only clients needing the tailnet, such as Termux or the desktop host. Leave Instagram outside. The laptop's Tailscale connection to USB ADB is independent. Preserve it during tests.
* **Optional VPN internet** — Include Instagram and choose a trusted [exit node](https://tailscale.com/docs/features/exit-nodes) for internet egress. This affects other included apps too. Normal tailnet routing alone leaves public traffic direct. A home exit exposes the home's public IP to sites. Check operator trust, DNS and exit reachability. Including Instagram can expose tailnet services, so withhold this mode if those services must remain inaccessible and filtering is unverified.
* The [Arch networking audit](arch-network.md) maps each session to its Android launcher. Termux subprocesses and the [PRoot desktop](../../modules/desktop-host/README.md) generally share their respective host UIDs. Verify actual socket ownership. The [native Arch trial](../../modules/arch-terminal/launcher.go) uses UID 65532 and a separate network namespace. Its Android download helper uses the app's network. Keep the trial offline. Future guest networking needs separate testing or a narrowly scoped authenticated broker. Linux programs sharing one UID cannot be routed individually by Android package lists.

## LAN restrictions

The [Android 16 source replay](local-network.md) found two ways that earlier UID or DNS map entries could outlive a policy change. These were simulated state transitions. Leave the per-app LAN switch unavailable until we can prove the full path, including cleanup, on-device.

Keep LAN policy independent of routing. [Android 16 local network protection](https://developer.android.com/privacy-and-security/local-network-permission) is opt-in. Do not assume a general per-app LAN permission. Tailscale's exit-node LAN setting affects the client, and tailnet grants limit identities and destinations. Neither guarantees per-app isolation on the phone. Test physical LAN, routed subnets, exit-side private networks, tailnet peers, localhost, multicast and IPv6 separately. Protect Linux services even on loopback. For strict denial, first evaluate destination rules in the chosen client or a controlled gateway covering all paths. If coverage fails, mark LAN-only restrictions unavailable. Defer privileged UID filtering pending a separate security review.

## Validation before Settings development

1. Use two disposable test apps with distinct UIDs and controlled endpoints. Record only pass/fail results. Preserve existing rules and check shared UIDs, package replacement and uninstall/reinstall.
2. Verify public IPv4 and IPv6 egress and DNS for both apps, including direct IP, UDP/QUIC, explicit network binding, existing sockets, VPN DNS, LAN, localhost, tailnet and Ethernet if available. Confirm a blocked app cannot use a helper as a proxy. Shared Play push may still arrive through the Play services UID.
3. Repeat during Wi-Fi to cellular handoff, disconnect, reconnect, client crash, exit loss, provider replacement and reboot before and after unlock. Require zero direct test traffic in strict mode. Confirm unrelated calls, messages, Termux, desktop networking and the USB control path still work. Restore originals and verify.
4. Only if the current workflow remains awkward, add a Settings summary with shortcuts to the existing app controls and client. Show configured policy separately from observed routing. Avoid writing VPN-private settings or claiming VPN coverage based on a switch. No new framework interface unless a measured gap justifies it.

## Settings validation on tiro

The [Settings module](../../modules/nubia-settings/README.md) adds a UID policy summary and a link to Android VPN settings. All 32 host combinations passed. On LineageOS 23.2 the signed app update displayed a restricted-network summary for a test app and the shortcut opened VpnSettings. No network switches were changed. [Android VPN routing](https://developer.android.com/develop/connectivity/vpn) remains under the client’s control. Tunnel loss, LAN, IPv6, DNS, Tailscale exit routes and Linux guest traffic remain untested.

### Follow-up on the Owner profile

A separate [Route Check](../../modules/route-check) run changed only the disposable app. Each row used a fresh process on Wi-Fi with no active tunnel for the app. TCP tests used port 443.

| Policy | Default | IPv4 | IPv6 | Name lookup | IPv4 loopback |
| --- | --- | --- | --- | --- | --- |
| Initial | Wi-Fi | OK | ConnectException | OK | OK |
| Network access off | None | SocketException | SocketException | UnknownHostException | SocketException |
| Wi-Fi and mobile off, VPN allowed | None | SocketException | SocketException | UnknownHostException | SocketException |
| Initial policy restored | Wi-Fi | OK | ConnectException | OK | OK |

Settings showed “VPN required by policy” in the third case. This establishes the observed no-tunnel behavior for these probes only. IPv6 lacked a positive control. DNS may be cached. No connected VPN, transition, physical LAN, guest UID or cellular path was tested. Treat especially the loopback failure as a reason to test Linux integration separately before applying restrictions to a terminal.

### Connected Tailscale trial

LineageOS 23.2 Owner on Wi-Fi, Tailscale 1.106.7, [app exclusions](https://tailscale.com/docs/features/client/android-app-split-tunneling), no exit node selected for the test. The tunnel route list covered the laptop and had no matching route for the public IPv4 probe. The laptop test connected to its tailnet address on TCP 22 without login. Each row used a new app process.

| Client | App policy | Default reported | Laptop | Public IPv4 | Name lookup | Loopback |
| --- | --- | --- | --- | --- | --- | --- |
| Included | Default | VPN | OK | OK | OK | OK |
| Included | VPN required | VPN | OK | Failed | Failed | OK |
| Included | VPN data off | VPN | Failed | Failed | Failed | Failed |
| Included | Default restored | VPN | OK | OK | OK | OK |
| Excluded | Default | Wi-Fi | Timeout | OK | OK | OK |
| Excluded | VPN required | None | Failed | Failed | Failed | Failed |
| Included again | VPN required | VPN | OK | Failed | Failed | OK |
| Included again | Default restored | VPN | OK | OK | OK | OK |

For Direct, leave Lineage access enabled and use the client exclusion. Disabling VPN data alone blocked even loopback here. For tailnet-only connectivity, the VPN-required combination worked for this laptop address while public IPv4 failed. For an internet-facing app such as Instagram, first verify a trusted exit node and consider its effect on every included app. Seeing VPN as the default cannot establish internet egress through a peer.

This trial covers fresh sockets only. A separate [established TCP test](app-routing-session.md) is ready for a controlled trial. It leaves open connected-session leaks during VPN loss, DNS path, IPv6, physical LAN, cellular and other UIDs. Tiro Arch Terminal's [launcher](../../modules/arch-terminal/launcher.go) creates a private network namespace. Its Android-side downloads need a separate test. For [Linux routing](arch-network.md), expect both Tiro Desktop PRoot profiles to share the desktop UID and Termux guests to use the Termux UID. Each launcher needs its own checks. The native Arch shell stays offline.
