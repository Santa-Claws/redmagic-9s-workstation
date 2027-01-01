# Split VPN in an offline Android 16 guest

Stock Android honored both the VPN provider's app selection and its single IPv4 route. For a provider that exposes these controls, start with its app list and routes. This test found no need to edit Android's native routing code for either operation. An independent Settings app cannot assume that it controls another provider's list.

## What the client saw

We ran the [two test apps](../../scripts/privacy/vpn-guest/) in Owner on AOSP Cuttlefish `aosp_cf_x86_64_only_phone`, build `BP4A.251205.006` (`14654133`, API 36), with SELinux enforcing. Android assigned UID 10116 to the client and 10117 to **Guest split VPN**. We reviewed the Android VPN consent dialog and chose **OK** inside the guest. There were no privileged grants.

The client opened a fresh UDP socket for each numeric destination without binding to a specific Android network. The two destination columns record receipt of the matching eight-byte payload (marker and nonce) or the socket error. A separate socket sent a datagram to itself at `127.0.0.1` and received it in every phase.

| State | Client default | 10.156.17.9 | 10.156.18.9 |
| --- | --- | --- | --- |
| Before consent and after each disconnect | None | ENETUNREACH | ENETUNREACH |
| Client included, 10.156.17.0/24 | VPN | Echo | ENETUNREACH |
| Client included, 10.156.18.0/24 | VPN | ENETUNREACH | Echo |
| Client omitted, 10.156.17.0/24 still connected | None | ENETUNREACH | ENETUNREACH |

Both runs in the same guest agreed. The provider uses `VpnService.Builder.addAllowedApplication` with just the client or, for omission, just the provider itself. Other apps stay outside the tunnel. The provider has no Internet permission. It reflects only a matching IPv4 UDP test packet from `10.156.0.1` to the selected address on port 4242. It has no upstream peer.

Loopback is the only successful direct control. The guest has no physical default route, so `ENETUNREACH` cannot establish a policy block or a kill switch. The client reported a VPN default for both included configurations even though the reachable destination changed. To evaluate physical fallback, see the [connected Tailscale trial](app-routing.md#connected-tailscale-trial) and [VPN-required rule replay](vpn-partial.md). This guest did not test lockdown, Internet egress, LAN isolation, DNS, IPv6 or established connections.

The runner checks for the connected route before each probe, explicitly closes the tunnel descriptor and checks disconnection between configurations. During development, an in-place route change showed the new route and a successful write to the tunnel while the client still timed out. The cause remains unresolved. Treat the results above as steady-state observations only.

## Replay

Use the private offline Cuttlefish lab with a fresh overlay, no personal data, no host networking, no USB, and only loopback in the controller. Its trusted `offline/ctl` serial adapter runs commands inside that controller. The adapter and Android images are separate lab inputs. Never substitute host ADB.

1. From the lab root, set `TRIAL` to the absolute path of `scripts/privacy/vpn-guest`, `FROZEN` to the frozen Android source root and `STOCK_OUT` to the matching LineageOS build output directory. Choose a fresh name. The build checks input hashes, uses a temporary signing key and verifies both test-only APKs. Leave this terminal open.

```sh
umask 077
name=split01
sha256sum --quiet -c offline/scripts.sha256 &&
  mkdir -m 700 "offline/$name" &&
  python3 -IB "$TRIAL/build.py" "$FROZEN" "$STOCK_OUT" "$PWD/offline/$name/apk" &&
  bash offline/boot "$name"
```

2. In a second terminal at the same lab root, use the same `name` and `TRIAL`. The runner checks the image, controller isolation, guest serial, Owner, two app UIDs and baseline before it pauses for consent.

```sh
bash offline/launch "$name" &&
  bash offline/probe "$name" &&
  python3 -IB "$TRIAL/exercise.py" "$name" --request "offline/$name/apk"
```

3. Review the system prompt inside this disposable guest. On a headless controller use the current guest UI hierarchy. Verify `com.android.vpndialogs.ConfirmDialog`, the **Guest split VPN** warning and its enabled **OK** button before selecting it. Stop on any mismatch. The runner never accepts consent.

```sh
python3 -IB "$TRIAL/exercise.py" "$name" --check
```

4. After the test, including on failure, run `bash offline/shutdown "$name"`. Confirm Android power down, controller scratch unmount and controller power down. Wait for the first terminal to exit before discarding only this run's overlay.
