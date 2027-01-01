# Android default network in App data usage

**Experimental, built and verified on the host.** The read-only row reports the default that Android assigns to the displayed app UID. The installed routing-only Settings update does not have this row. It keeps the existing Lineage controls, Android VPN shortcut and optional Tailscale link independent.

Only Settings running as the system UID in Owner is eligible. The target must be one ordinary installed non-system app, with no shared UID or instant app status, matching package identity and Internet permission. The row starts hidden. On resume it registers one default callback for the target on the main thread. On pause it drops the preference reference and current network before unregistering. It neither polls nor requests a network. There is no network log, endpoint probe, traffic interception or storage.

The frozen Android 16 module exposes registerDefaultNetworkCallbackForUid. ConnectivityService enforces NETWORK_SETTINGS or MAINLINE_NETWORK_STACK for an explicit UID and also checks network state access. This Settings APK already has NETWORK_SETTINGS and ACCESS_NETWORK_STATE. It needs no new permission, reflection, root, service or change to the manifest. This is a platform build interface. Ordinary SDK apps should observe their own default with [Android’s public callback](https://developer.android.com/develop/connectivity/network-ops/reading-network-state).

## Interpreting the result

* **VPN** requires the VPN transport and no NOT_VPN capability. A VPN can also advertise its underlying Wi-Fi or cellular transport. Its default does not establish the route to a specific address or the use of an exit node.
* **No VPN on the default network** requires NOT_VPN and no VPN transport. Sockets may still use different networks.
* **Blocked** requires a positive callback for the current network. Clearing the callback restores the transport summary. No claim is made that negative callbacks cover every Lineage firewall rule.
* Missing, contradictory or lost signals leave no confirmed default. A failure to register reports status unavailable. Old-network callbacks are ignored. There is no fallback to the Settings process’s default.

## Build and check

Use the [Nubia overlay](../../../modules/nubia-settings/), then optionally the [Tailscale overlay](../../../docs/development/tailscale-settings.md). After merging those files onto a disposable source tree, run these from the project root. Use a fresh output directory.

```sh
p=scripts/privacy/default-network
python3 -IB "$p/test.py" "$FROZEN"
python3 -IB "$p/stage.py" "$MERGED_SETTINGS" "$NEW_OVERLAY"
```

Merge the four output files over the staged Settings sources. If using the [Owner shortcuts](../../../docs/development/owner-settings.md), merge those too. Regenerate source and resource lists and build the matching Settings target. For the full build with Owner, Tailscale and default network, compare the aligned APK with the previously verified routing-only update.

```sh
python3 -IB "$p/verify_apk.py" "$ROUTING_APK" "$CANDIDATE" --tools "$TOOLS"
```

Both supported inputs, four drift refusals, pinned SDK compilation and 57 simulated callback and eligibility cases passed. The full unsigned candidate retained all 26,137 previous definitions and added eight classes, 24 resource names and five rows. Linked manifest and package inventory checks passed. The same optional AppFunctions R8 warning remains as in the Owner build. These checks verify structure. They cannot establish authenticity, arbitrary method equivalence or runtime behavior. Verify signatures separately and keep the previous signed APK for rollback.

On an approved test installation, compare against the [routing trial](../../../docs/development/app-routing.md) across VPN and non-VPN states. Include repeated Back navigation and network changes with the page paused. Confirm no retained callback, unchanged app policies and unchanged Nubia and VPN controls. Omit this four-file overlay to build the previous variant.
