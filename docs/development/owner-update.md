# Cumulative Settings update review

The later [Compose update and phone trial](owner-spa.md) cover the active App info screen on LineageOS 23.2. The results below apply to this intermediate build.

The offline comparison passed from the saved routing update to the aligned [Owner summary build](owner-summary.md) with SHA-256 `c7e667e48858a771782755b307027bea550e0cf2bf8389a14c86021046bad119`. The candidate was unsigned. No new component, manifest permission or policy writer appeared. Settings still runs under the highly privileged `android.uid.system` identity.

## Before changing access

The saved routing build hides the individual network choices while access is off. The candidate previews them. On either build, the [read-only Instagram helper](../../scripts/privacy/README.md) can show the saved switches without unblocking the app. Neither preview tests connectivity.

Record the original switches and Tailscale list mode and membership privately. Restoring the previous Settings APK restores the interface only. It does not undo app policy or VPN changes. **Clear access** revokes grants immediately on the earlier build. The candidate asks first. Reopening shared items may require selecting them again.

## What changed

| Area | Comparison |
| --- | --- |
| Manifest | Identical after resolving resource IDs. Same 392 activities, 23 aliases, 35 receivers, 19 services and 11 providers. 362 explicitly exported. Same 136 permission requests and 3 permission definitions. |
| Compiled resources | 20,861 → 20,917 names. Only the existing `tiro_net_blocked`, `tiro_net_require_vpn` and `tiro_net_no_permission` strings changed. All 65 checked default strings matched source. |
| APK contents | Apart from the three DEX files, resource table and signature metadata, 3,581 entries were identical. 138 XML files only moved typed references. App info gained three initially hidden rows. App data usage gained two wrapping rows. The Nubia screen stayed unchanged. |
| DEX | 26,137 → 26,155 defined classes. 150,968 → 151,039 methods with 82 additions, 11 removals and 15 changed bodies. The only newly referenced external type was `java.util.HexFormat`. |

The 15 changed bodies break down as follows.

- **App info (3)** refreshes the [permission summaries](owner-settings.md) and [Instagram storage hint](owner-summary.md).
- **Storage (5)** changes the clear-access click and view setup. The data-button initializer and two generated listeners changed through lambda renumbering. Clear data and clear cache still delegate to their existing handlers. The [confirmation](owner-access.md) guards the existing bulk revoke. Confirming can clear temporary grants too.
- **Network (7)** changes two Data Saver callbacks, two lifecycle callbacks, both preference refresh methods and the policy description. Six private policy readers were replaced by one UID policy read per refresh or callback. The other five removed signatures came from regenerated storage listeners and bridges.

Of 82 additions, 66 belong to 18 new classes. The rest cover the storage dialog, generated listener changes and UID-aware App info refresh. After normalizing generated string IDs, existing class metadata changed only for Settings string constants, two new private fields for the dialog and network observer, and one synthetic listener interface.

Changed or added methods call `getUidPolicy` at three sites, register and unregister a default-network callback for the app UID and check an app operation. The [Tailscale shortcut](tailscale-settings.md) checks the package, version, signing certificate, restrictions and target activity. It opens a fixed settings destination. It sends no target app choice. The network display cannot establish VPN coverage or enforce a kill switch. These changes do not implement Storage Scopes or Contact Scopes.

## Replay the check

Use a trusted copy of the previous routing APK and its independently recorded digest. Point `TOOLS` at the host directory containing aapt2 and zipalign, and `FROZEN` at the reviewed LineageOS checkout. Run from the public repository root.

```sh
python3 -IB scripts/privacy/owner-update/verify_apk.py "$PREVIOUS" "$CANDIDATE" \
    --expected-baseline-sha256 "$BASELINE_SHA256" --tools "$TOOLS" \
    --dexdump "$FROZEN/prebuilts/sdk/tools/linux/bin/dexdump" --list-methods
```

The review compares resolved instructions and ignores physical DEX offsets. Exact payload digests cover DEX data outside that comparison, the resource table and both changed screen XML files. A new build with different payloads needs fresh review. Substituting either input for the other failed as expected.

Signature metadata is excluded from the payload comparison. Verify the signer and rollback package independently before installation. Live rendering, active resource overlays, routing behavior and grant handling require device tests.
