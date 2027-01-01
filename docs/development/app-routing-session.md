# Testing an established TCP connection under Owner policy

The [fresh socket trials](app-routing.md) left a separate question open. Does data still flow over an existing connection after the test UID loses VPN access? This probe measures round trips on one TCP connection to a laptop on the same tailnet. It cannot establish public egress, zero packet leakage or a general kill-switch guarantee. A tailnet peer can disappear simply because its route disappeared, regardless of policy.

Use the [policy observer](routing-trial.md) to time a controlled change, sample only the test UID and check restoration. See the [RedMagic results](#redmagic-results) for observations with the tunnel connected.

## RedMagic results

On LineageOS 23.2 in Owner, the VPN covered the laptop on a private tailnet. The listener accepted only the test peer for one short session at a time. Both IP families had partial VPN coverage. We left the VPN client, its exclusions and other apps unchanged.

**The first control was misleading.** The original probe stopped at 11 replies when Settings covered it, despite no policy change. Android logged a process freeze. Keeping the probe fullscreen produced 45 replies. Route Check v5 adds an optional picture-in-picture window to allow testing with Settings open. It entered after the first reply, stayed visible until the worker finished and needed no extra app permissions.

| Visible session | Replies on both ends | Policy samples | First restrictive sample | Last echo |
| --- | ---: | ---: | ---: | ---: |
| Default, before changes | 45 | 41 | — | 45.80 s |
| Turn off Allow network access | 12 | 17 | 13.09 s | 12.20 s |
| Turn off VPN data only | 15 | 20 | 16.18 s | 15.27 s |
| Default, after restoration | 45 | 42 | — | 45.90 s |
| Require VPN before starting | 45 | 42 | From start | 46.13 s |

Times use the listener’s monotonic clock from the start of each run. The observer recorded **zero echoes between restrictive samples** in the two mid-session changes. The listener reached its idle limit about five seconds after each last echo. Two navigation attempts stopped before applying a change and are excluded. We verified the initial policy after each run, restored the original default twice at the end and removed the test app. The listener was closed.

This is evidence of interrupted round trips for one already open TCP connection. It cannot show that no traffic escaped, identify the exact cutoff or establish behavior when the VPN disconnects. The VPN-required success applies to a covered destination. Check [fresh socket results](app-routing.md#connected-tailscale-trial) for the different behavior of public addresses.

## Host results

The disposable API 36 build passed signature checks and declares only INTERNET and ACCESS_NETWORK_STATE. Eight loopback protocol cases passed. This panel requires Android 13 or later and rejects any matching throw or unreachable route. Both checks precede the connection. A policy change between the checks and the TCP handshake remains possible.

## Private trial

Use only your own laptop and the disposable [Route Check](../../modules/route-check) app. Confirm the laptop and phone addresses privately. Skip this test if the tailnet range overlaps another network, the required route is missing, or existing firewall rules prevent the trial. Keep the control path independent of the phone VPN. Do not open public ports, disable firewalls or change unrelated app policies.

1. Start a fresh process normally without intent extras. Choose **Connected session**. Leave **Run once** untouched to avoid its independent DNS and public network checks.
2. On the laptop run `python3 -B modules/route-check/listener.py` from the project root in a private terminal. Enter the laptop tailnet IPv4, then the permitted phone tailnet IPv4 at the hidden prompts. The listener binds only the specified laptop address on TCP 43871 and waits 45 seconds. A first connection from any other address ends the attempt. Ctrl+C stops it. No service remains installed.
3. Enter the laptop tailnet IPv4 in the masked phone field with a trusted keyboard. Keep addresses out of commands, clipboards, reports and captures. Enable **Keep visible (PiP)** and select **Start session**. Verify the counter is visible over Settings before making any change. The probe checks the active VPN and a matching route with prefix length at least 10. A default route alone is insufficient. Normal policy selects the socket route. The checks cannot prevent a concurrent network change. A TCP handshake exposes routing metadata to the destination. The fixed greeting identifies the test protocol and provides no authentication.
4. First run a control with no changes. Expect 45 numbered replies roughly one second apart. Verify both ends. Neither end writes address logs. The listener sends a fixed greeting and echoes only the next expected single-byte sequence value. No app content, credentials or DNS lookups are needed.
5. For a separately approved policy trial, start a fresh listener and process. Record the original settings. After several replies, change one condition for the disposable UID, such as removing its VPN access. Leave the connection open and observe both counters. Record only the transition, last confirmed reply count and outcome. Repeated replies after enforcement should have taken effect warrant investigation. A single in-flight reply is ambiguous. Restore the original policy, verify it and repeat the control. Use **Stop session** to cancel. Starting again requires a fresh process.

## Limits

There is no reconnect, service, wake lock, automatic policy edit or persistence. Switching apps leaves the worker running while Android allows. Destroying the activity closes the socket. A 60-second elapsed-time check stops additional heartbeats and each read has a three-second timeout. The listener limits the exchange to about 65 seconds with a five-second idle timeout. Process suspension, activity recreation, device sleep, a server timeout or missing initial replies make a policy result inconclusive. Reproduce with the probe visible and an independent control. A timeout shows missed replies. It cannot establish whether outbound data reached another path. Check listener counts separately.

## Offline verification

The normal APK build runs `PeerTest` and `session_test.py`. The latter exercises Java against Python via IPv4 loopback with an ephemeral port. The complete session, wrong source, wrong greeting, malformed echo, cancellation, elapsed deadline, midstream loss and stalled peer cases passed. The host build checked the disposable signature and unchanged network-only manifest permissions. No real VPN, handset, listener on a tailnet or policy transition was tested in this run.
