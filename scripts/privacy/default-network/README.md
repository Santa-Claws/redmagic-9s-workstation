# Android default network in App data usage

**Experimental. The policy hints have passed host tests and an unsigned Settings build.** The read-only row reports the default that Android assigns to the displayed app UID. This overlay keeps the existing Lineage controls, Android VPN shortcut and optional Tailscale link independent.

Only Settings running as the system UID in Owner is eligible. The target must be one ordinary installed non-system app, with no shared UID or instant app status, matching package identity and Internet permission. The row starts hidden. On resume it registers one default callback for the target on the main thread. On pause it drops the preference reference and current network before unregistering. It neither polls nor requests a network. There is no network log, endpoint probe, traffic interception or storage.

The frozen Android 16 module exposes registerDefaultNetworkCallbackForUid. ConnectivityService enforces NETWORK_SETTINGS or MAINLINE_NETWORK_STACK for an explicit UID and also checks network state access. This Settings APK already has NETWORK_SETTINGS and ACCESS_NETWORK_STATE. It needs no new permission, reflection, root, service or change to the manifest. This is a platform build interface. Ordinary SDK apps should observe their own default with [Android’s public callback](https://developer.android.com/develop/connectivity/network-ops/reading-network-state).

## Interpreting the result

* **VPN** requires the VPN transport and no NOT_VPN capability. A VPN can also advertise its underlying Wi-Fi or cellular transport. Its default does not establish the route to a specific address or the use of an exit node.
* **VPN default routes** reports IPv4 only, IPv6 only, both or neither once Android supplies link properties. Unknown means there is no current route result. A subnet route or even two complementary /1 routes do not constitute a /0. A VPN without a default route can still handle specific destinations. A VPN with a default route can still have exclusions.
* **VPN routes** shows more detail when the link has additional routes. For each family, the summary prefers a unicast /0, then complementary low and high /1 halves, then specific unicast prefixes, then no forwarding route shown. A lone /1 or two copies of one half count as specific. There is no attempt to infer coverage by combining smaller subnets. A listed throw route can cause lookup to continue elsewhere and an unreachable route can reject a destination. These indicators describe entries in the table. They do not say which entry wins or whether any packet leaves the VPN.
* **No VPN on the default network** requires NOT_VPN and no VPN transport. Sockets may still use different networks.
* **Blocked** requires a positive callback for the current network. It takes priority over route changes. When Android clears the block, the latest summary returns. No claim is made that negative callbacks cover every Lineage firewall rule.
* Missing, contradictory or lost signals leave no confirmed default. A failure to register reports status unavailable. Old-network callbacks are ignored. There is no fallback to the Settings process’s default.

The row uses the [link properties callback](https://developer.android.com/reference/android/net/ConnectivityManager.NetworkCallback#onLinkPropertiesChanged(android.net.Network,%20android.net.LinkProperties)) without synchronous lookups. In the frozen Android 16 Connectivity module, LinkProperties.java lines 1120 and 1163 inspect the current link’s route list. RouteInfo.java lines 426, 444 and 460 require a [unicast route](https://developer.android.com/reference/android/net/RouteInfo#getType()) with a zero-length prefix and the corresponding address family. Throw and unreachable routes never count as defaults. LinkProperties.getRoutes at line 750 can filter non-unicast routes under the platform compatibility change EXCLUDED_ROUTES. Missing indicators cannot rule out exclusions. Only per-family category bits survive the route callback. No destination, interface or address is displayed or saved. Switching networks, loss and a conflicting transport signal clear stale route results. This check cannot establish reachability or whether a given socket is protected.

When Android reports a VPN and both route lists are known, the row can add one of two hints. Turning VPN data off while allowing Wi-Fi or mobile data suggests checking app exclusions in the VPN client. Requiring VPN without a visible /0 or complementary /1 pair in either family suggests checking internet routes or the exit node. This includes specific routes that could collectively cover the internet. Neither hint infers actual connectivity. A master block, missing Internet permission or all three transports off suppresses both hints.

The helper receives the same policy inputs as the switches on resume and each preference refresh. A network callback reuses that snapshot. Reopen the screen after outside policy changes. The hints add no network or policy lookups.

## Build and check

Use the [Nubia overlay](../../../modules/nubia-settings/), then optionally the [Tailscale overlay](../../../docs/development/tailscale-settings.md). After merging those files onto a disposable source tree, run these from the project root. Use a fresh output directory.

```sh
p=scripts/privacy/default-network
python3 -IB "$p/test.py" "$FROZEN"
python3 -IB "$p/stage.py" "$MERGED_SETTINGS" "$NEW_OVERLAY"
```

Merge the four output files over the staged Settings sources. If using the [Owner shortcuts](../../../docs/development/owner-settings.md), merge those too. Regenerate source and resource lists and build the matching Settings target.

The two hints add two strings. With Owner, Tailscale, saved policy summaries and VPN prefix categories already present, compare the rebuilt aligned APK to the previous prefix APK.

```sh
python3 -IB "$p/verify_apk.py" "$PREFIX_APK" "$CANDIDATE" --tools "$TOOLS" --previous-prefixes --hints
```

Choose flags by baseline. Use all flags in the applicable row for a candidate including [saved policy summaries](../../../modules/nubia-settings/README.md).

| Aligned baseline | Flags | Added resource names | Added rows |
|---|---|---:|---:|
| Original routing only | `--retained --prefixes --hints` | 45 | 5 |
| Original default network row | `--previous-default --retained --prefixes --hints` | 21 | 0 |
| Default route summaries | `--previous-routes --retained --prefixes --hints` | 17 | 0 |
| Saved policy summaries | `--previous-retained --prefixes --hints` | 10 | 0 |
| VPN prefix categories | `--previous-prefixes --hints` | 2 | 0 |

For earlier candidates without hints, omit `--hints` in the first four rows and subtract two names. The first two comparisons also support candidates without saved policy summaries by omitting `--retained` and subtracting seven names. To replay historical APK comparisons before prefix support, omit `--prefixes` in the first three rows and subtract eight names. The verifier checks normalized layouts, manifest, ZIP inventory, DEX types and definitions. Wording of existing strings can change. Verify signatures separately and keep the previous signed APK for rollback.

Both supported input layouts, four source drift refusals, pinned Android 36 module SDK compilation and 181 synthetic callback, policy and eligibility checks passed. Tests exercise five digest-pinned platform method bodies, synthetic route lists, real Java address objects and staged format strings. The simulated inventories include four route, six saved policy and six negative cases each for prefixes and hints. AAPT2 compiled and linked all 20 row strings against the public API 36 SDK in an isolated resource package. The earlier aligned unsigned route and retained-policy APKs still pass their seven-name comparison. The previous Android 16 prefix build finished all 79 final steps. Its aligned unsigned APK passed both comparisons, with eight additional strings and no new rows over the saved policy candidate, and 43 strings and five rows over the installed routing version. The hint build finished all 81 final steps. Its aligned unsigned APK (SHA-256 `2d0fcb45f54db4a9f586f693b84c4ab177f3b04b543a6ca265f580f43cffa0bc`) passed all five comparisons in the table, including the actual routing rollback APK. These checks cover package content and alignment. Signing and live verification remain pending.

On an approved test installation, compare against the [routing trial](../../../docs/development/app-routing.md) across VPN and non-VPN states. Include repeated Back navigation and network changes with the page paused. Confirm no retained callback, unchanged app policies and unchanged Nubia and VPN controls. Omit this four-file overlay to build the previous variant.
