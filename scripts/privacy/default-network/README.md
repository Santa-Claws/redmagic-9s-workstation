# Android default network in App data usage

**Experimental. The route extension has passed host tests.** The read-only row reports the default that Android assigns to the displayed app UID. This overlay keeps the existing Lineage controls, Android VPN shortcut and optional Tailscale link independent.

Only Settings running as the system UID in Owner is eligible. The target must be one ordinary installed non-system app, with no shared UID or instant app status, matching package identity and Internet permission. The row starts hidden. On resume it registers one default callback for the target on the main thread. On pause it drops the preference reference and current network before unregistering. It neither polls nor requests a network. There is no network log, endpoint probe, traffic interception or storage.

The frozen Android 16 module exposes registerDefaultNetworkCallbackForUid. ConnectivityService enforces NETWORK_SETTINGS or MAINLINE_NETWORK_STACK for an explicit UID and also checks network state access. This Settings APK already has NETWORK_SETTINGS and ACCESS_NETWORK_STATE. It needs no new permission, reflection, root, service or change to the manifest. This is a platform build interface. Ordinary SDK apps should observe their own default with [Android’s public callback](https://developer.android.com/develop/connectivity/network-ops/reading-network-state).

## Interpreting the result

* **VPN** requires the VPN transport and no NOT_VPN capability. A VPN can also advertise its underlying Wi-Fi or cellular transport. Its default does not establish the route to a specific address or the use of an exit node.
* **VPN default routes** reports IPv4 only, IPv6 only, both or neither once Android supplies link properties. Unknown means there is no current route result. A subnet route or even two complementary /1 routes do not constitute a /0. A VPN without a default route can still handle specific destinations. A VPN with a default route can still have exclusions.
* **No VPN on the default network** requires NOT_VPN and no VPN transport. Sockets may still use different networks.
* **Blocked** requires a positive callback for the current network. It takes priority over route changes. When Android clears the block, the latest summary returns. No claim is made that negative callbacks cover every Lineage firewall rule.
* Missing, contradictory or lost signals leave no confirmed default. A failure to register reports status unavailable. Old-network callbacks are ignored. There is no fallback to the Settings process’s default.

The row uses the [link properties callback](https://developer.android.com/reference/android/net/ConnectivityManager.NetworkCallback#onLinkPropertiesChanged(android.net.Network,%20android.net.LinkProperties)) without synchronous lookups. In the frozen Android 16 Connectivity module, LinkProperties.java lines 1120 and 1163 inspect the current link’s route list. RouteInfo.java lines 426, 444 and 460 require a [unicast route](https://developer.android.com/reference/android/net/RouteInfo#getType()) with a zero-length prefix and the corresponding address family. Throw and unreachable routes never count. Only the summary ID is retained. Switching networks, loss and a conflicting transport signal clear stale route results. This check cannot establish reachability or whether a given socket is protected.

## Build and check

Use the [Nubia overlay](../../../modules/nubia-settings/), then optionally the [Tailscale overlay](../../../docs/development/tailscale-settings.md). After merging those files onto a disposable source tree, run these from the project root. Use a fresh output directory.

```sh
p=scripts/privacy/default-network
python3 -IB "$p/test.py" "$FROZEN"
python3 -IB "$p/stage.py" "$MERGED_SETTINGS" "$NEW_OVERLAY"
```

Merge the four output files over the staged Settings sources. If using the [Owner shortcuts](../../../docs/development/owner-settings.md), merge those too. Regenerate source and resource lists and build the matching Settings target. For a full build with Owner, Tailscale and default network, compare against the previously verified aligned APK containing the original default network row. This mode expects four additional string names and unchanged DEX types, definitions, ZIP inventory, manifest and checked layouts. The fallback VPN summary also changes wording.

```sh
python3 -IB "$p/verify_apk.py" "$PREVIOUS_DEFAULT_APK" "$CANDIDATE" --tools "$TOOLS" --previous-default
```

For the original routing-only baseline use `"$ROUTING_APK"` and omit `--previous-default`. This expects 28 additional resource names and five rows.

Both supported inputs, four source drift refusals, pinned SDK compilation and 89 simulated callback and eligibility checks passed. Host tests execute five digest-pinned Android route methods using synthetic route data. The APK comparison test uses synthetic inventories with four route and six retained-policy negative cases. Verify the rebuilt APK and its signature separately and keep the previous signed APK for rollback. Inventory checks cannot establish authenticity, arbitrary method equivalence or runtime behavior.

For candidates with the [retained network policy summaries](../../../modules/nubia-settings/README.md), add `--retained` to the relevant command above. If the baseline includes all four route summaries already, use the following instead.

```sh
python3 -IB "$p/verify_apk.py" "$PREVIOUS_ROUTES_APK" "$CANDIDATE" --tools "$TOOLS" --previous-routes --retained
```

This last comparison expects seven new resource names and unchanged preference rows. It compares normalized layouts and inventory, and permits changes to the wording of existing strings. On the phone, a saved switch describes what will be allowed after unblocking. It cannot predict the path of a live socket.

The aligned, unsigned comparison build passed all three comparisons on the frozen source. The installed routing baseline gained 35 string names and five rows. The default-network baseline gained 11 string names and the four-route baseline gained seven, both with unchanged rows. These results cover the archive and compiled resources. They give no assurance about signing, installation or traffic on hardware.

On an approved test installation, compare against the [routing trial](../../../docs/development/app-routing.md) across VPN and non-VPN states. Include repeated Back navigation and network changes with the page paused. Confirm no retained callback, unchanged app policies and unchanged Nubia and VPN controls. Omit this four-file overlay to build the previous variant.
