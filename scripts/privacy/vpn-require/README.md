# Require VPN — optional host experiment

This independent Settings overlay prototypes one explicit **Require VPN** action on the app data usage page. The production source has an empty trial certificate pin. The row stays hidden and no package can be approved. There is no activation option in the staging tool. The normal read-only network summary stays separate.

## Decision and recovery

The action asks to disable Wi-Fi and mobile data for the selected app outside a VPN. The confirmation names the package and displays how to restore the original pair of switches. It warns about internet loss, existing connections, work delegated to other apps and Tailscale. Dismissing, pausing or leaving the page cancels the dialog. A positive click is guarded against obscured touches.

Only an ordinary installed Owner app with an exclusive application UID, declared and granted internet permission, and a single verified signer can qualify. The trial additionally requires Route Check and the empty-by-default pin. This excludes daily apps, Android system packages, Tailscale, Termux and our desktop tools. No package role list or app inventory is collected. The checks reject shared identities, disabled or suspended packages, VPN services including disabled ones, active or always-on VPN providers and anything other than ignored raw activation app ops for both VPN types. An unavailable lookup, configuration restriction, disabled stock control or unrecognized screen target suppresses the action.

A fresh snapshot at confirmation must match the package, UID, signer, install/update times, version and exact policy. The page, provider and eligibility checks run again. Existing all-network or VPN restrictions and callers already requesting both bits are ineligible. The helper calls the stock policy manager once to add the combined bits. It never clears restrictions, retries after failure or changes VPN selection. A readback confirms only the saved mask. The stock service can catch a failed VPN dispatch while still storing that mask. An ambiguous result asks for manual verification.

If ever tested on a disposable system, record the two switch positions first. Restore them manually on that same page before uninstall or UID reuse. For example, if Wi-Fi was already off, re-enable mobile data only. Removing the overlay does not restore policy. A package manager lookup and policy write are separate Binder operations. Concurrent replacement or policy changes after the last check remain a race. Do not extend the trial to real apps based on these tests.

## Host checks

Use a private temporary directory and the pinned frozen Lineage tree, its stock output, JDK 21 and the matching host aapt2 on PATH. Run from this folder.

```sh
python3 -IB test.py "$TREE" "$STOCK_OUT"
python3 -IB test.py "$TREE" "$STOCK_OUT" "$DEFAULT_NETWORK_OVERLAY"
```

The second command optionally checks insertion over the separately staged default-network overlay as well as stock. To inspect a disabled four-file delta only, use a fresh private destination outside the source tree.

```sh
python3 -IB stage.py "$TREE/packages/apps/Settings" "$NEW_OUTPUT"
```

The tests check the exact input hashes, lifecycle and XML insertions, no other changed lines, refusal of drift, and isolated AAPT2 resource compilation/linking. Javac checks the actual helper against the stock platform framework, API 36 system SDK, AndroidX Preference and generated string IDs. Missing AndroidX annotation metadata can produce three warnings. This is a helper compile only. The separate full build check below covers integration and resource merging. Runtime permission checks and UI still need validation.

The JVM fixture replays the page identity predicate and helper with modeled Android services and UI. It uses the frozen policy constants and selected policy service methods pinned by [routing-lifecycle](../routing-lifecycle/test.py). The extracted code covers the synchronized OR update, mask transition, in-memory policy store and VPN request. Logging, permission enforcement, persistent storage, other policy handlers and actual dispatch are modeled or omitted. Tests run twice, once for Route Check and once with a neutral package substituted only in the temporary JVM source. Each run exercises the disabled case before substituting an artificial certificate digest, 64 policy combinations, exact undo advice, cancellation, replay, identity and permission changes, ambiguous queries, provider transitions and failures before and after a write. The two modeled runs pass 2,728 checks each. No actual certificates, keys, installed apps or devices are used.

## Limits of the request

- Stock AppDataUsage.java uses the same manager at setAppRestriction. NetworkPolicyManagerService.java lines 3373–3393, 3419–3421, 3439–3450 and 3489–3494 explain the combined update and the saved-mask caveat.
- An eligible VPN can cover only part of IPv4 or IPv6. Android can report an applicable VPN without an internet default. Tailscale may need a selected exit node and can still reach peers. A VPN requirement neither picks that node nor isolates local networks.
- The stock ConnectivityService and netd route rules need real packet validation for disconnects, split routes, VPN handover, DNS, LAN, existing sockets, bypassable networks and special exempt traffic. Receivers or services doing work under another UID, including download handlers and Linux sessions, have their own network access.
- There is no verified kill switch here. Never infer enforcement from a confirmation, a saved mask, Settings connectivity or another UID's traffic.

## Full disabled Settings build comparison

The subsequent isolated full Settings build completed 81 of 81 steps. From this folder, compare the unsigned aligned prefix build with the unsigned aligned trial build. Use the matching host tools directory containing aapt2 and zipalign.

```sh
python3 -IB verify_apk.py "$PREFIX_APK" "$REQUIRE_APK" --tools "$TOOLS"
```

The original build added ten DEX definitions. A 23-step incremental rebuild after the [Android 16 dialog regression](android16/) added exactly one more generated click handler. The revised verifier accepts this rebuild and rejects the old trial missing that handler. Supplying the same APK twice failed with `unchanged APK`. This separate checker leaves all read-only build checks unchanged.

- The archive inventory and alignment matched. Only the new hidden, nonpersistent, nonsearchable action was added to the app network layout. The eight new resource names and their compiled default text matched the source. For the remaining payload including AndroidManifest.xml, the checker compares uncompressed bytes, allowing reindexed typed XML references to the same string names. The resources.arsc table itself is checked by resource names and the new default values. Other resource values and pseudolocalizations are outside this comparison.
- Eleven DEX definitions appeared, including the action, its snapshot record, two AppDataUsage lambdas and compiler helpers. One generated CircularIconsView Icons record helper disappeared. The only additional external type was the ServiceInfo array. A separate inspection with the frozen SDK dexdump showed the Icons caller using its Record0 helper for the old hash signature and the new Target Record0 helper for the shared string method. The trial pin initializer allocated a zero-length byte array.
- The checker validates type and definition changes. It does not inspect method bodies. The separate disassembly observation applies only to this build. Signature material, runtime access, UI and enforcement require independent checks. Passing this experiment gives no approval to install or activate it.
