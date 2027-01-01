# REDMAGIC 9S Pro Workstation

Hardware controls for LineageOS and a native ARM64 Linux desktop experiment for the REDMAGIC 9S Pro (NX769J, tiro). The goal is to switch between the phone and Hyprland while Android keeps running.

**Experimental source for developers.** This repository contains no flashable ROM, firmware, APKs or signing keys. The same device identifier can cover different hardware and firmware variants. Never infer flash compatibility from the codename alone.

[Sandboxed Google Play integration plan](docs/development/sandboxed-play.md) covers one Owner, Instagram permissions and ROM validation. See [per-app VPN routing](docs/development/app-routing.md) for LineageOS and Tailscale.

[QPR2 integration tests](scripts/play-merge/README.md) cover the experimental framework port. The [Instagram permission review](scripts/privacy/README.md) works independently.

[Desktop package rehearsal](scripts/linux/arch-stage/desktop.md) covers the host package checks and separate PRoot trial image.

## What has run on hardware

| Component | Observed result | Open work |
| --- | --- | --- |
| [Magisk 31.1](docs/development/init-boot.md) | LineageOS 23.2 booted with a patched init_boot. Verified magiskd as UID 0 with SELinux enforcing | OTA handling, longer-term stability and rollback testing |
| [Nubia dashboard](modules/nubia-settings/) | On LineageOS 23.2, Settings search finds the Nubia controls. Fan Control and the trigger toggle work | Measure cooling under load |
| [Trigger Check](modules/trigger-check/) | Foreground Android app received both triggers separately and together, matching kernel counts | Verify disabled behavior |
| [Trigger Mapper](modules/trigger-mapper/) | On LineageOS, the left shoulder tapped Reset Counts in Trigger Check while the right kept its original key. The editor restored the saved location | Test gameplay, app transitions and other rotations |
| [Phone development](configs/tiro-desktop/) | Touch keyboard, Nano file persistence, Python, Git archive, Make and native C/C++ builds passed on LineageOS | Portrait only. Standalone OpenSSH client tested offline. Neovim, Fish, Node, CMake, CTest and offline npm passed with optional bundles. Pacman dependency issue remains |
| [Web preview](configs/tiro-desktop/#preview-a-local-page-in-android) | Arch served a local demo to Android Jelly. JavaScript input and Back to Kitty passed | Guest Firefox failed on Wayland and X11 with sandbox overrides cleared. Avoid the default launcher, which inherits sandbox overrides |
| [Tiro Desktop audio](modules/desktop-host/) | Two rising notes repeated clearly on the built-in speaker through Arch paplay, PipeWire and AAudio on LineageOS | Headphones, Bluetooth, call interruptions and microphone input untested |
| [Game Space switch](docs/development/slider.md) | [Tiro Desktop](modules/desktop-host/) resumed and returned to Android Home twice with the physical switch. Kitty stayed open | Two empty desktop cycles passed unplugged. Mapper reconnected automatically and the switch passed after reboot and unlock. Background retention under memory pressure remains untested |
| [Wayland test](modules/arch-terminal/wayland/) | Offline Arch server. Touch moves a grid target and GLES sun. An unmodified Arch Weston sample animated via XDG shell | Single client, copied frames, no Hyprland yet on this path |
| [Tiro Arch Terminal](modules/arch-terminal/) | Phone launcher opens an offline PTY as tiro. Android HTTPS download and offline Arch signature verification tested | General guest networking, full terminal rendering and graphical sessions |
| [Arch package staging](scripts/linux/arch-stage/) | 85 signed packages verified on the host. Isolated database restore and two native trial sessions passed | Hook-dependent functions and desktop validation |
| [Persistent Arch base](scripts/linux/arch-base/) | Two separate non-root sessions shared home storage and read the Pacman database | Package downloads and accelerated desktop |
| [Arch chroot probe](scripts/linux/arch-probe/) | Native aarch64 Bash ran as UID 65534 in a temporary offline chroot with SELinux enforcing | Graphics and sound in the full guest |
| [Rooted Linux host](docs/development/linux-host.md) | Kernel lacks PID namespaces. KGSL and DRM render nodes present | Test chroot graphics and isolation |
| [Arch and Hyprland](docs/development/trierarch.md) | Rootless Hyprland 0.57.2 and Kitty ran on LineageOS. Zink reported Turnip Adreno 750. Speaker playback previously tested on stock OS | Test external displays, input and idle power |
| [Arch graphics probe](modules/arch-terminal/) | Vulkan DMA-BUF reimport and GPU inversion 16,384/16,384. FD750 GLES 4,096/4,096 | Direct GPU buffer presentation and sustained performance |
| [Vulkan compute](benchmarks/vulkan/) | Stock OS test passed. On LineageOS the non-root Arch trial verified all 65,536 results twice with Turnip | Measure compositor acceleration separately |

Cellular reliability and long-term daily use on this LineageOS build remain unverified.

## Start developing

Run the offline checks from the repository root on Linux with Bash, Python 3.10+ and Go. No phone, Android checkout or signing keys are needed. The controller test uses a temporary localhost socket.

```sh
python3 -B tests/test_nubia_settings.py
python3 -B tests/test_init_boot.py
python3 -B -m unittest discover -s tests -p 'test_sign_release.py'
bash tests/slider-preview.sh
bash tests/slider-session.sh
python3 -B tests/slider-control.py
go test scripts/slider/portable/*.go
```

For Android bring-up, inspect the [pinned device manifest](configs/android/tiro-os11-local-manifest.xml). It mixes device revisions from different upstream branches and requires a separate LineageOS source tree. It does not pin the entire platform. The [AVB configuration helper](scripts/setup/prepare-avb-config.py) edits a disposable checkout in place. The [offline signer](scripts/setup/sign-release.py) assumes Android host tools, a matching target-files archive and private project keys. It writes unencrypted key material during initialization. Keep it on encrypted storage. Never install rehearsal builds or change a patch date to claim missing fixes.

## Contributing

Open an issue or pull request with one focused change. Include the OS family, relevant version, expected behavior and test result. Distinguish replay tests from hardware observations. For device changes, describe how to undo them. Remove serial numbers, account names, network details and personal paths from reports. Keep logs, backups, binaries, signing material and proprietary vendor files offline.

Independent project. Device sources are tracked by [nubia-sm8650-devs](https://github.com/nubia-sm8650-devs), with platform code from [LineageOS](https://github.com/LineageOS) and desktop integration from [Trierarch](https://github.com/Beauty114514/trierarch-app).

See [offline init_boot inspection](docs/development/init-boot.md) for the experimental root preparation checks and AVB limitations.
