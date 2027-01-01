# VPN required with a split tunnel

Android can report a VPN default with no VPN blocking reason while the app can reach only some destinations. In the [Tailscale trial](app-routing.md#connected-tailscale-trial) with no exit node, the included app reached a tailnet peer. Its public IPv4 probe failed with VPN required and succeeded with the requirement removed. The default stayed VPN.

## What Settings can say

Keep **VPN required by policy**, **Current default network** and announced route coverage separate. For partial coverage, the [Settings hint](../../scripts/privacy/default-network/tiro_default_network.xml) can warn that internet access may be limited and suggest checking routes or the exit node. An excluded app can be blocked by the requirement. Only attribute a block to VPN when Android reports that reason.

Neither a VPN default nor an absent blocking reason confirms an exit node, working internet, LAN isolation or a functioning kill switch. A route through the VPN tells us nothing about what the peer forwards.

## Where the packet goes

Consider an ordinary app opening a fresh, unbound, unprotected socket with a usable physical default. For a VPN that includes the UID and disallows bypass, netd orders the VPN table at 13000, the optional UID prohibition at 14000 and the example physical UID rule at 22998. Lower numbers run first.

| VPN table result | No requirement | UID prohibition installed |
| --- | --- | --- |
| Forwarding route | VPN | VPN |
| No matching route | Physical table | Prohibited |
| Throw route | Physical table | Prohibited |
| Unreachable route | Unreachable | Unreachable |

Exclusion skips the VPN lookup for that UID. A bypassable VPN comes after the prohibition, so it cannot satisfy the requirement either. These results assume no earlier rule intervenes. A physical table lookup alone establishes no successful connection.

LineageOS also removes Wi-Fi and cellular access for the VPN-required combination. The replay deliberately keeps an eligible physical rule, as could happen with Ethernet, to isolate the effect of the prohibition. It does not reconstruct the phone's Wi-Fi rules.

## Source and replay

The [runner](../../scripts/privacy/vpn-partial/test.py) checks seven frozen Android 16 input hashes. It compiles the UID rule builders and serializer from `system/netd/server/RouteController.cpp` (241–365, 520–543, 824–850, 1036–1051) with preference constants from `ConnectivityService.java` (1031, 1051). The fixture reads the emitted IPv4 and IPv6 requests in memory and models the matching rules for two adjacent UIDs. No socket is opened.

The following observations come from source review. The replay does not run the framework or kernel.

* `ConnectivityService.java` (2932–2943, 8424–8434, 13535–13547) checks for an applicable VPN that disallows bypass when computing the VPN blocking reason. This check takes no destination. `NetworkPolicyManagerService.java` (1277–1289, 3419–3458) dispatches the VPN requirement and transport restrictions separately.
* `FwmarkServer.cpp` (188–198) and `NetworkController.cpp` (303–308, 899–921) explain the physical network mark used here. A VPN rule can match that mark before a physical rule.
* Under `kernel/nubia/sm8650/net`, `core/fib_rules.c` (259–343), `ipv4/fib_rules.c` (108–142) and `ipv6/fib6_rules.c` (196–262) explain rule matching and continuation on `-EAGAIN`. See `ipv4/fib_semantics.c` (128–139) and `ipv6/route.c` (1078–1080) for throw and unreachable results.

One injected error rejects the IPv6 prohibition after IPv4 succeeds. The builder returns an error without undoing IPv4. An IPv6 miss then reaches the modeled physical table while IPv4 remains prohibited. `ConnectivityService.java` (8437–8482) logs netd failure and continues updating its records and interface filtering. Other enforcement may still block traffic. This simulation establishes no device leak.

Run from the checkout on Linux with Python 3, C++17, Linux headers and `strlcpy`. Set `FROZEN` to the frozen Android tree and `SCRATCH` to an existing private directory.

```sh
TMPDIR="$SCRATCH" python3 -IB scripts/privacy/vpn-partial/test.py "$FROZEN" "$SCRATCH"
```

Expected output is `PASS 30 modeled lookups and 2 simulated partial-install lookups`. The test supplies the VPN table result. It does not select prefixes, exercise DNS, test tunnel transitions or evaluate firewall and ingress filters.
