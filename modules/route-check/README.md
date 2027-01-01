# Tiro Route Check

Disposable foreground probe for LineageOS per-app controls. Build with an API 36 Android jar, JDK 17+, Python 3.10+, Android build tools on PATH and zip. Run `ANDROID_JAR=/absolute/path/android.jar ./build.sh`. The resulting `out/RouteCheck.apk` uses a throwaway signer. Verify the selected device and package absence before installing. Each rebuild needs a clean install.

## Passive observation

Open the app and leave the buttons alone. Version 4 shows Android's default for this app, its blocked status and the [advertised prefixes](../../docs/development/route-coverage.md) for IPv4 and IPv6. [Coverage](../../docs/development/route-prefix-check.md) summarizes which addresses have an advertised unicast route on that link. Android 13+ separates unicast defaults, split halves, more specific routes and explicit throw and unreachable entries. Older versions show default routes only. It checks no hosts. Android can still route particular destinations differently. The monitor unregisters when hidden or when entering the connected-session panel.

For automation on the selected device, filter the activity dump to the one line beginning with `ROUTE_WATCH`. It includes a fresh active-network sample taken independently of the [callback](https://developer.android.com/reference/android/net/ConnectivityManager.NetworkCallback). A changed or absent sample can indicate a transition or blocked access. The separate `ROUTE_PREFIXES` line describes the same callback snapshot by family. It reports `unknown` until link properties arrive. The monitor omits addresses, network IDs, app lists and histories.

## Active checks

Tap **Run once** to sample the default network and try TCP port 443 on Cloudflare's public IPv4 and IPv6 DNS addresses, Android name resolution for example.com and a temporary listener on IPv4 loopback. Remote endpoints can see the connecting address. No HTTP or application data is sent. DNS may be cached. A successful TCP connection alone cannot identify the exit route.

Record the initial app policy, force-stop and reopen between runs, and wait for all pending labels to settle. Restore the policy and repeat the baseline before removing org.redmagicworkstation.routecheck. See [test results](../../docs/development/app-routing.md). No root or VPN service required.

## Optional Tailscale peer

To compare inclusion with exclusion, pass `--es peer "$PEER"` to an explicit Android activity start. Use only a laptop you control, with an existing reachable SSH service. The optional destination must be a canonical IPv4 address within 100.64.0.0/10. Keep it out of Git and screenshots. Verify the displayed address before tapping. The probe opens TCP port 22 and closes it without attempting authentication. Exclusion can send this connection outside the tunnel, so check for overlapping address space first. A timeout alone cannot prove isolation.

Record the VPN client's original split-tunnel mode and exclusions. Change only the probe's entry, keep the exit node setting fixed, and repeat the test after restoring the original policy. Verify that the VPN includes the peer's route and check public addresses separately.

## Established connection test

The separate **Connected session** panel checks one existing TCP connection to a short-lived [laptop listener](listener.py). Launch normally without extras and skip **Run once**. The masked input requires Android 13+ and a specific tailnet route through an active VPN. A matching throw or unreachable route prevents the test from starting. No policy changes are automated. This checks continuity to a private peer only. See the [test procedure and limits](../../docs/development/app-routing-session.md). The build runs loopback-only protocol tests.
