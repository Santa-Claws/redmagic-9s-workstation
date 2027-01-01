# Android default network in App data usage

**Experimental. The unsigned coverage build passed host checks. Device verification is pending.** The read-only row reports the default that Android assigns to the displayed app UID. This overlay keeps the existing Lineage controls, Android VPN shortcut and optional Tailscale link independent.

Only Settings running as the system UID in Owner is eligible. The target must be one ordinary installed non-system app, with no shared UID or instant app status, matching package identity and Internet permission. The row starts hidden. On resume it registers one default callback for the target on the main thread. On pause it drops the preference reference and current network before unregistering. It neither polls nor requests a network. There is no network log, endpoint probe, traffic interception or storage.

The frozen Android 16 module exposes registerDefaultNetworkCallbackForUid. ConnectivityService enforces NETWORK_SETTINGS or MAINLINE_NETWORK_STACK for an explicit UID and also checks network state access. This Settings APK already has NETWORK_SETTINGS and ACCESS_NETWORK_STATE. It needs no new permission, reflection, root, service or change to the manifest. This is a platform build interface. Ordinary SDK apps should observe their own default with [Android’s public callback](https://developer.android.com/develop/connectivity/network-ops/reading-network-state).

For the combined build with Tailscale, apply the [expanded rows](../settings-wrap/) last so long summaries remain readable on narrow displays.

## Interpreting the result

* **VPN** requires the VPN transport and no NOT_VPN capability. A VPN can also advertise its underlying Wi-Fi or cellular transport. Its default does not establish the route to a specific address or the use of an exit node.
* **VPN default routes** reports IPv4 only, IPv6 only, both or neither once Android supplies link properties. Unknown means there is no current route result. A subnet route or even two complementary /1 routes do not constitute a /0. A VPN without a default route can still handle specific destinations. A VPN with a default route can still have exclusions.
* **VPN routes** lists each family’s unicast /0, complementary /1 halves, specific routes or lack of forwarding routes, plus throw and unreachable entries. Two copies of the same /1 still count as specific. [Longest-prefix coverage](../../../docs/development/route-prefix-check.md) adds detail for partial, conflicting or fully shadowed routes and for complete coverage assembled from smaller prefixes. A throw can continue lookup elsewhere. An unreachable route can reject traffic.
* **No VPN on the default network** requires NOT_VPN and no VPN transport. Sockets may still use different networks.
* **Blocked** requires a positive callback for the current network. It takes priority over route changes. When Android clears the block, the latest summary returns. No claim is made that negative callbacks cover every Lineage firewall rule.
* Missing, contradictory or lost signals leave no confirmed default. A failure to register reports status unavailable. Old-network callbacks are ignored. There is no fallback to the Settings process’s default.

The Android 16 integer callback distinguishes BLOCKED_REASON_LOCKDOWN_VPN from other reasons. If this bit is set, even alongside others, the row says a VPN requirement is blocking access. It does not identify which VPN, setting or exclusion caused the block. Other nonzero values and the boolean fallback report a generic block. Loss of the default clears the reason. A missing default alone never establishes a block.

In the frozen module see ConnectivityManager.java lines 889, 4180–4190 and 4436–4457 for the bit and overloads. ConnectivityService.java lines 8424–8434, 13535–13547 and 13579–13591 evaluate the selected UID and whether a VPN applies. The Direct hint also warns that an excluded app may remain blocked when a VPN is required.

The row uses the [link properties callback](https://developer.android.com/reference/android/net/ConnectivityManager.NetworkCallback#onLinkPropertiesChanged(android.net.Network,%20android.net.LinkProperties)) without synchronous lookups. In the frozen Android 16 Connectivity module, LinkProperties.java lines 1120 and 1163 inspect the current link’s route list. RouteInfo.java lines 426, 444 and 460 require a [unicast route](https://developer.android.com/reference/android/net/RouteInfo#getType()) with a zero-length prefix and the corresponding address family. Throw and unreachable routes never count as defaults. LinkProperties.getRoutes at line 750 can filter non-unicast routes under the platform compatibility change EXCLUDED_ROUTES. Missing indicators cannot rule out exclusions. Only per-family category bits survive the route callback. No destination, interface or address is displayed or saved. Switching networks, loss and a conflicting transport signal clear stale route results. This check cannot establish reachability or whether a given socket is protected.

When Android reports a VPN and both route lists are known, the row can add one of two hints. Turning VPN data off while allowing Wi-Fi or mobile data suggests checking app exclusions in the VPN client. If the app requires a VPN and neither family shows complete unicast coverage, the hint suggests checking internet routes or the exit node. A /0 with an active /32 hole can now trigger it. Four complementary /2 routes can clear it. A conflict between forwarding and exclusion at the winning prefix leaves coverage uncertain. Neither hint infers actual connectivity. A master block, missing Internet permission or all three transports off suppresses both hints.

The staged Java file includes the same digest-pinned prefix evaluator as Route Check. The two trees live only during a link callback. An unknown route type, an invalid prefix, a read error, more than 512 total entries or more than 8,192 combined prefix bits across both families clears coverage and both hints. Only the VPN label remains. A blocked callback always wins.

### One policy read per refresh

The staged AppDataUsage reads the UID policy once for the switches, summary and hints. The previous code read cellular and Wi-Fi restrictions separately. A transition from cellular blocked to Wi-Fi blocked between those calls could display “VPN required” even though neither policy required a VPN. The reverse transition could hide both restrictions. The frozen NetworkPolicyManagerService returns the full mask under its UID rules lock in getUidPolicy.

The normal refresh and the two Data Saver callbacks use the displayed app item’s key. A matching member UID can still trigger a refresh. The callback’s explicit allowlist or denylist value takes precedence as before. The separate Data Saver lookup, Internet permission check and asynchronous network callbacks can have different timestamps. A network callback reuses the last policy snapshot. Reopen the screen after outside policy changes. All policy setters stay unchanged. A coherent display cannot establish packet delivery, VPN exit coverage or successful kernel enforcement.

For each supported layout, the host test runs the stock and staged Java refresh methods against a simulated manager with no setters. It checks 1,536 stable cases, 1,536 changes after the first snapshot and six controls that reproduce the two stock races on all three entry points. The test uses frozen policy constants and verifies callback membership, UID selection and one read per refresh. This covers the values entering the preference renderer. Device verification of this change is pending.

## Build and check

Use the [Nubia overlay](../../../modules/nubia-settings/), then optionally the [Tailscale overlay](../../../docs/development/tailscale-settings.md). After merging those files onto a disposable source tree, run these from the project root. Use a fresh output directory.

```sh
p=scripts/privacy/default-network
python3 -IB "$p/test.py" "$FROZEN"
python3 -IB "$p/stage.py" "$MERGED_SETTINGS" "$NEW_OVERLAY"
```

Merge the four output files over the staged Settings sources. If using the [Owner shortcuts](../../../docs/development/owner-settings.md), merge those too. Regenerate source and resource lists and build the matching Settings target.

Coverage and the specific VPN reason add five strings. Four evaluator classes and one compiler-generated marker appear in DEX. The marker has no class data, interfaces or static values. With Owner, Tailscale, saved policy summaries, prefix categories and hints already present, compare the rebuilt aligned APK to the previous hint APK.

```sh
python3 -IB "$p/verify_apk.py" "$HINT_APK" "$CANDIDATE" --tools "$TOOLS" --previous-hints --coverage
```

Choose flags by baseline. Use all flags in the applicable row for a candidate including [saved policy summaries](../../../modules/nubia-settings/README.md).

| Aligned baseline | Flags | Added resource names | Added rows |
|---|---|---:|---:|
| Original routing only | `--retained --prefixes --hints --coverage` | 52 | 5 |
| Original default network row | `--previous-default --retained --prefixes --hints --coverage` | 26 | 0 |
| Default route summaries | `--previous-routes --retained --prefixes --hints --coverage` | 22 | 0 |
| Saved policy summaries | `--previous-retained --prefixes --hints --coverage` | 15 | 0 |
| VPN prefix categories | `--previous-prefixes --hints --coverage` | 7 | 0 |
| VPN hints | `--previous-hints --coverage` | 5 | 0 |

The routing-only comparison includes 17 Owner strings. The first coverage build used 15 and added 50 names in total. All other rows assume matching Owner strings on both sides. To compare the latest guidance against the original coverage build, use the [Owner verifier](../../../docs/development/owner-settings.md) with `--previous-owner` and expect two new names and unchanged rows.

For earlier candidates without coverage, omit `--coverage` in the first five rows and subtract five names. For candidates without hints, omit `--hints` in the first four rows and subtract two names. The first two comparisons also support candidates without saved policy summaries by omitting `--retained` and subtracting seven names. To replay historical APK comparisons before prefix support, omit `--prefixes` in the first three rows and subtract eight names. The verifier checks normalized layouts, manifest, ZIP inventory, DEX types and definitions. Wording of existing strings can change. Verify signatures separately and keep the previous signed APK for rollback.

Both supported input layouts, four source drift refusals, pinned Android 36 module SDK compilation and 231 synthetic callback, policy and eligibility checks passed. Tests exercise five digest-pinned platform method bodies, synthetic route lists, real Java address objects and staged format strings. The simulated inventories include four route, six saved policy and six negative cases each for prefixes and hints, plus eleven negative checks on coverage resources and DEX contents. AAPT2 compiled and linked the 25 row strings against the public API 36 SDK in an isolated resource package. The earlier aligned unsigned route and retained-policy APKs still pass their seven-name comparison. The previous Android 16 prefix build finished all 79 final steps. Its aligned unsigned APK passed both comparisons, with eight additional strings and no new rows over the saved policy candidate, and 43 strings and five rows over the installed routing version. The hint build finished all 81 final steps. Its aligned unsigned APK (SHA-256 `2d0fcb45f54db4a9f586f693b84c4ab177f3b04b543a6ca265f580f43cffa0bc`) passed all five pre-coverage comparisons, including the actual routing rollback APK. The coverage build finished all 80 final steps. The aligned unsigned APK (SHA-256 `7b46ccc119cd68532a71399c1a2eb2b5bad6ddbfcf169e8d3c933ff9542ff9a1`) passed six comparisons with the earlier 15 Owner names. The follow-up with guidance passed the two-name Owner comparison and the 52-name check against the installed routing version. The disabled VPN action overlay also passed its separate source integration test and remains excluded. These checks cover package content and alignment. Signing and live verification remain pending.

The isolated build with one policy read also passed. Its aligned unsigned APK has SHA-256 `01d5e5ff47e305ac9dd5c0f0b87592d3cf82fbf75ff30e24e38dbf5a2d845798`. Archive inventory, DEX type and class sets, normalized manifest and layouts, and resource names matched the guidance build. The full baseline comparison found 52 new string names and five rows relative to the signed routing fallback. The separately tested VPN action stays out of this build.

On an approved test installation, compare against the [routing trial](../../../docs/development/app-routing.md) across VPN and non-VPN states. Include repeated Back navigation and network changes with the page paused. Confirm no retained callback, unchanged app policies and unchanged Nubia and VPN controls. Omit this four-file overlay to build the previous variant.
