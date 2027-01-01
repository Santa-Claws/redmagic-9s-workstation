# Tiro Route Check

Disposable foreground probe for LineageOS per-app controls. Build with an API 36 Android jar, JDK 17+, Python 3.10+, Android build tools on PATH and zip. Run `ANDROID_JAR=/absolute/path/android.jar ./build.sh`. The resulting `out/RouteCheck.apk` uses a throwaway signer. Verify the selected device and package absence before installing. Each rebuild needs a clean install.

## Passive observation

Open the app and leave the buttons alone. Version 5 shows Android's default for this app, its blocked status and the [advertised prefixes](../../docs/development/route-coverage.md) for IPv4 and IPv6. [Coverage](../../docs/development/route-prefix-check.md) summarizes which addresses have an advertised unicast route on that link. Android 13+ separates unicast defaults, split halves, more specific routes and explicit throw and unreachable entries. Older versions show default routes only. It checks no hosts. Android can still route particular destinations differently. The monitor unregisters when hidden or when entering the connected-session panel.

For automation on the selected device, filter the activity dump to the one line beginning with `ROUTE_WATCH`. It includes a fresh active-network sample taken independently of the [callback](https://developer.android.com/reference/android/net/ConnectivityManager.NetworkCallback). A changed or absent sample can indicate a transition or blocked access. The separate `ROUTE_PREFIXES` line describes the same callback snapshot by family. It reports `unknown` until link properties arrive. The monitor omits addresses, network IDs, app lists and histories.

## Active checks

Tap **Run once** to sample the default network and try TCP port 443 on Cloudflare's public IPv4 and IPv6 DNS addresses, Android name resolution for example.com and a temporary listener on IPv4 loopback. Remote endpoints can see the connecting address. No HTTP or application data is sent. DNS may be cached. A successful TCP connection alone cannot identify the exit route.

Record the initial app policy, force-stop and reopen between runs, and wait for all pending labels to settle. Restore the policy and repeat the baseline before removing org.redmagicworkstation.routecheck. See [test results](../../docs/development/app-routing.md). No root or VPN service required.

## Optional Tailscale peer

To compare inclusion with exclusion, pass `--es peer "$PEER"` to an explicit Android activity start. Use only a laptop you control, with an existing reachable SSH service. The optional destination must be a canonical IPv4 address within 100.64.0.0/10. Keep it out of Git and screenshots. Verify the displayed address before tapping. The probe opens TCP port 22 and closes it without attempting authentication. Exclusion can send this connection outside the tunnel, so check for overlapping address space first. A timeout alone cannot prove isolation.

Record the VPN client's original split-tunnel mode and exclusions. Change only the probe's entry, keep the exit node setting fixed, and repeat the test after restoring the original policy. Verify that the VPN includes the peer's route and check public addresses separately.

## Established connection test

The separate **Connected session** panel checks one existing TCP connection to a short-lived [laptop listener](listener.py). Launch normally without extras and skip **Run once**. The masked input requires Android 13+ and a specific tailnet route through an active VPN. A matching throw or unreachable route prevents the test from starting. No policy changes are automated. This checks continuity to a private peer only. See the [test procedure and limits](../../docs/development/app-routing-session.md). The build runs loopback-only protocol tests.

### Optional visible control in version 5

A session can stall when Android hides the activity. For a control run, open **Connected session**, enter the peer, choose **Keep visible (PiP)** and tap **Start session**. The checkbox starts off on each new panel. Devices without picture-in-picture support disable it. Wait for the first verified echo and the floating counter before switching to Settings. If Android refuses PiP or the app loses focus before the first reply, repeat with the app in the foreground. There is no automatic retry or background service.

Expand the window to use **Stop session** or read the final status. The floating view shows the reply count and **Ended** when the worker finishes. It stays available for inspection until expanded or dismissed. The normal one-shot and passive screens never request PiP. Android can still throttle, dismiss or stop the app.

For a selected test device, filter the activity dump to the session line.

```sh
adb -s "$SERIAL" shell dumpsys activity org.redmagicworkstation.routecheck/.Check | grep ROUTE_SESSION
```

Before a session the line reads `ROUTE_SESSION inactive`. An example during testing is `ROUTE_SESSION replies=11 done=false pip=true`. The count includes only validated echoes. The worker records it independently of UI updates. `done=true` means the worker finished, including cancellation or a connection failure. `pip=true` reports Android's current mode. It cannot establish that the window stayed visible for an entire run.

First run a full 45-reply visible control with the original policy while viewing Settings, then repeat with the single intended change. Compare the listener’s count and any connection errors. A stall by itself cannot distinguish scheduling, loss of connectivity or enforcement. The host tests exercise the opt-in and counters, loopback protocol, and delayed UI callbacks. Entry and completion in PiP passed in [five RedMagic sessions](../../docs/development/app-routing-session.md#redmagic-results). Other devices and leaving PiP mid-session remain untested.
