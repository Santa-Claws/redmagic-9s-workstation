# Nubia in Android Settings

The existing destination is Settings → System → Nubia settings. This module adds a top-level entry above System in both homepage layouts. It calls the existing NubiaParts activities and registers a search provider. Hardware access stays with NubiaParts.

## Stage the source

Use a clean, disposable LineageOS 23.2 checkout with the matching sm8650-common tree. From the workstation repository root, set ANDROID to the absolute path of that checkout.

```sh
: "${ANDROID:?Set ANDROID to the checkout path}"
work=$(mktemp -d)
python3 modules/nubia-settings/stage.py \
  "$ANDROID/packages/apps/Settings" \
  "$ANDROID/device/nubia/sm8650-common/parts" \
  "$work/Settings"
diff -ru --exclude=.git "$ANDROID/packages/apps/Settings" "$work/Settings"
```

A diff exit code of 1 means files differ. Review the changes before copying the staged src and res directories into packages/apps/Settings in the disposable checkout. Keep the staged copy outside the Android tree to avoid duplicate modules. The script checks manifest targets and layout anchors, then copies icons from NubiaParts. Stop and review any upstream mismatch.

After selecting your normal tiro build target in the Android build environment, run `m Settings`. Integrate through your own ROM signing process. An app update requires the matching platform certificate and compatible manifest. Never share private platform keys.

## Verify

Check both controls open and that navigation leaves the fan and trigger values unchanged. Search for fan and trigger separately. On a same-version update the existing Settings Intelligence index returned no results for fan. The Nubia controls later became searchable without clearing app data. Individual query terms still need separate checks. Fan Control and the trigger switch both worked. Use [Trigger Check](../trigger-check/) to assess event delivery. Discard the disposable checkout to undo source changes.

The optional **Trigger mappings** row opens the separately installed [Nubia Trigger Mapper](../trigger-mapper/). The dashboard checks for its explicit activity when resumed. This shortcut grants no accessibility capabilities.

## App network policy

Staging also extends App info → Wi-Fi & mobile data for standard application UIDs. The existing **Allow network access** summary describes the saved policy. A link at the bottom opens the system VPN page for applications in the current user with Internet permission. Android's VPN configuration restriction applies to the link. Opening the page leaves all six LineageOS switches unchanged.

* **Direct** — Exclude the app in the VPN client. Check device-wide lockdown before relying on direct connectivity.
* **VPN** — Include the app in the client and configure an exit node for internet routing if needed. Turning off both Wi-Fi and mobile data for this app while leaving network access and VPN data on requests LineageOS VPN lockdown.
* **Blocked** — Switch off Allow network access. Turning off individual transports can leave Ethernet or other paths available.

The summary describes UID policy, including a warning when multiple packages appear in the app group. It cannot identify client exclusions, current egress, VPN availability or LAN access. The shortcut uses the stock VPN fragment and does not read or change client configuration. See the [routing test plan](../../docs/development/app-routing.md) before relying on strict routing.

With the staged directory from above, run the host checks from the repository root using Python 3 and a JDK.

```sh
python3 modules/nubia-settings/tests/test_network.py \
  "$ANDROID/packages/apps/Settings" "$work/Settings"
```

These checks cover the 32 policy inputs, six original switches and VPN navigation wiring. On a test device, verify the summary updates after a switch change and on return from VPN settings. Check a grouped UID and an app without Internet permission. Verify administrator restrictions and keep the original policies for restoration. The host checks cannot establish traffic enforcement.
