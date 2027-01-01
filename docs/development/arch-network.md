# Owner network controls for Arch and Hyprland

**Source review, host tests and a read-only Owner snapshot.** No guest or traffic was started for the snapshot. For ordinary Linux tools that need Tailscale, start with the Android package running the tool. Keep the native Arch chroot offline. There is no evidence here of an active escape from a selected network policy.

## Choose the right package

| Workload | Expected network identity from the reviewed sources | Scope of an Owner setting |
| --- | --- | --- |
| Tiro Desktop, slider Hyprland and manual tirolab | `org.redmagicworkstation.desktop` launches the Trierarch CLI directly. Both profile installers require PRoot. | These sessions should share the desktop host's real UID. A single rule would affect both profiles and all their programs. The separate upstream Trierarch app needs its own rule. |
| Termux and its Arch or Alpine PRoot | The [guest script](../../scripts/linux/guest) optionally calls Android-side `getaddrinfo` first and binds the resulting hosts file into PRoot. | Expect Termux's app UID for resolution and connections. Omitting `--resolve` does not create an offline session. IP connections remain possible. |
| Tiro Arch Terminal, optional signed package check | `org.redmagicworkstation.archterminal` performs two fixed HTTPS requests with redirects disabled before invoking Magisk. It sends bytes to the verifier after the ready message. | The terminal app's policy governs its Android fetch. A cached file or a successful guest signature check cannot establish a route. |
| Native Arch shell, trial, verifier, GPU, Wayland and Weston | The [launcher](../../modules/arch-terminal/launcher.go) locks its thread, unshares the network namespace, enters the chroot, sets no-new-privileges, drops supplementary groups, sets GID and UID to 65532 and checks them before guest execution. | No configured uplink. Picking the terminal in Tailscale does not connect the chroot. Old experimental online-shell behavior described in the [terminal history](../../modules/arch-terminal/README.md) has been removed. |
| Base smoke test and earlier one-shot probe | [Base](../../scripts/linux/arch-base/main.go) specifies UID/GID 65532. [Probe](../../scripts/linux/arch-probe/main.go) specifies 65534. Both request a new network namespace. | Separate short-lived helpers. Neither represents the PRoot desktop. |

[Desktop.java](../../modules/desktop-host/Desktop.java), [slider setup](../../scripts/slider/install.sh) and [trial setup](../../scripts/linux/arch-stage/trial-profile.sh) establish the host launch and profile choices. This review does not trace the upstream APK's native code. A PRoot display of guest root does not establish Android root or socket ownership. The real Android UID, effective groups, SELinux domain and any delegated connections still need confirmation. Moving the desktop to Home can leave programs running. Its idle-exit listener uses a FIFO. The optional [USB trial importer](../../scripts/linux/arch-stage/send_trial.py) uses a separate loopback transfer through ADB. A working import would say nothing about internet access.

## Why the distinction matters

The following source locations refer to the pinned Android 16 checkout.

* In `frameworks/base`, `core/java/android/os/UserHandle.java` and `Process.java` classify ordinary app IDs as 10000 through 19999. `services/core/java/com/android/server/net/NetworkPolicyManagerService.java` checks `UserHandle.isApp` in its UID policy setters. Neither native test UID qualifies. A package-level Lineage block on the terminal cannot be relied upon to follow a process after it changes identity.
* `data/etc/platform.xml` associates INTERNET with the inet group, defined as 3003 in `system/core/libcutils/include/private/android_filesystem_config.h`. The native launcher clears supplementary groups. This alone cannot prove isolation. In `packages/modules/Connectivity/bpf/progs/netd.c`, a missing app-ID entry defaults to INTERNET before the owner firewall check. That does not guarantee socket access or a usable route. Retain the separate namespace even if a previous build returned a socket error.
* `frameworks/base/services/core/java/com/android/server/connectivity/Vpn.java` expands listed packages to their UIDs and corresponding SDK sandbox UIDs. The Owner range runs from 0 through 99999. A list including only the terminal excludes UID 65532. A list excluding the terminal can still cover 65532, as can a full Owner range. This is a range calculation only. Neither creates a physical connection inside an isolated namespace.
* Lockdown has distinct paths. Under `packages/modules/Connectivity/service/src/com/android/server`, `ConnectivityService` passes ranges to netd for outbound restrictions. `connectivity/PermissionMonitor` intersects ranges with known installed app IDs when updating ingress lockdown rules. A standalone 65532 is absent from the modeled installed set. Do not promise a kill switch for a future networked native guest based on membership in an Owner range.

The [existing Tailscale review](app-routing.md) describes Android app inclusion and exclusion. A tailnet route does not establish public internet egress through an exit node. An Android helper, VPN transport or proxy makes connections under its own effective identity. Keep the mirror check explicit and limited to its existing fixed inputs. Avoid generic forwarding, shared grants or adding a network group to the native launcher.

**Low-impact improvement.** Add a read-only label to the terminal's existing check box explaining that the download uses Tiro Arch Terminal's Android network and the shell stays offline. In desktop help, identify Tiro Desktop as the common selector for both PRoot profiles. No root grant, networking service or routing change is necessary. Before offering a verified status, separately measure app-side and guest socket ownership, DNS, IPv4, IPv6, tailnet reachability and tunnel loss with controlled test endpoints.

## Inspect the installed apps

Use an authorized USB transport with the intended RedMagic selected in `ANDROID_SERIAL`. The check requires LineageOS 23.2, Owner in front, SELinux enforcing and one connected VPN owned by Tailscale. Run the following from the repository root.

```sh
adb shell -T sh -s < scripts/privacy/arch-network/snapshot.sh
```

The [script](../../scripts/privacy/arch-network/snapshot.sh) reads package ownership, Connectivity's current VPN UID ranges, Lineage policy masks and process state. It reduces those records on the phone. Only fixed labels, range membership, masks and counts are returned. Each package must have its own ordinary Owner UID. Identities, membership and policy must agree before and after sampling. Unavailable or ambiguous samples exit unsuccessfully. Output formatting is specific to this build. The snapshot cannot authorize changes or verify enforcement.

* `included` means a VPN UID interval contains this app. `outside` means none does. Neither status verifies a particular connection. An advertised VPN can cover only some destinations.
* In this branch the reject bits are `0x8000` for Wi-Fi, `0x10000` for cellular, `0x20000` for VPN and `0x40000` for all. A zero mask says nothing about runtime permissions, current routes or Android's other blocking rules.
* `live` counts visible non-zombie processes, including sleeping ones. `exited` counts zombies. `proot` and `hyprland` use exact process names. Renamed processes, threads and programs that changed identity can be missed.

Two snapshots passed on Android 16. They distinguished a per-app cellular restriction from VPN membership, zero policy and a missing package. Tiro Desktop, Tiro Arch Terminal and Trierarch matched the locally verified, signed packages. At idle Desktop had two live processes and nine exited PRoot children, with no visible active Hyprland. A separate process-parent check identified those children. No process, policy or network setting was changed.

A later [Termux Owner install](../../scripts/linux/termux-owner/README.md) changed the snapshot from absent to included in Tailscale's UID ranges with a zero Lineage policy mask. Bash ran under that same app UID. This checks membership and shell identity only. Internet egress, split paths and disconnection behavior still need traffic tests.

`python3 -IB scripts/privacy/arch-network/test_snapshot.py` checks the shell parser against synthetic dumps, including a single UID, disjoint ranges, an empty range set, malformed sections, stale package ownership and changed values.

## Offline regression check

From the public checkout with Python 3, run either command. The second also reads the local Android source root.

```sh
python3 -IB scripts/privacy/arch-network/check.py
python3 -IB scripts/privacy/arch-network/check.py "$FROZEN"
```

Both passed on the reviewed source. The check reads manifest and helper text and rejects six in-memory regressions involving namespace setup, groups, UID, descriptor forwarding, redirects and opt-in. The extended check verifies nine Android source hashes and exercises a synthetic Owner interval model including SDK sandbox offsets and missing package names. This is a source-change alarm. It does not execute Android code, prove all control-flow paths, inspect installed APKs or establish live enforcement.
