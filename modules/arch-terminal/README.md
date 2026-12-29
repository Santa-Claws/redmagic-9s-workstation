# Tiro Arch Terminal

A line-oriented Bash console for the [persistent ARM64 base](../../scripts/linux/arch-base/). Works with the fixed installation path and guest identity in that project. This is a PTY with a simple text interface. The display does not interpret terminal escape sequences. Use plain command output and avoid full-screen editors.

## Privileges and scope

The app asks Magisk to execute one packaged ARM64 launcher when Start is tapped. Its executable path comes from Android's native library directory. No command is taken from an Android intent. The APK declares INTERNET for mirror DNS lookup and has no background service. Magisk authorization still trusts the whole app with root until the grant is revoked. Keep the signing key separate from the ROM and review the app before each update.

The launcher opens a PTY, creates a private network namespace when offline, enters the fixed chroot, requests no-new-privileges and clears supplementary groups. It drops UID and GID to 65532 before starting the shell or forwarding terminal input. It mounts no Android files or devices. A chroot shares the kernel. It is unsuitable for hostile workloads or credentials. The active Android keyboard can see typed commands.

## Build

Use Linux, Go, JDK 17+, zip and Android SDK Build Tools with aapt2, d8, apksigner and zipalign on PATH. Set ANDROID_JAR to the absolute path to API 36 android.jar, ARCH_KEYSTORE to a dedicated private single-key app keystore and ARCH_PASSWORD_FILE to its private password file. The key and keystore must use the same password. Keep both outside this repository. Run `bash build.sh` in this directory. The script builds and verifies out/TiroArch.apk without contacting a device.

## Operation

Grant only Tiro Arch Terminal in Magisk. Leave Android Shell unprivileged. Tap Start, enter a command, then tap Send or use the keyboard action. Try `id`, `pwd`, `uname -m` and `pacman -Q bash glibc`. The default session is offline. The Online checkbox resets after each session. Privileged package changes remain unavailable.

## Optional networking

Select Online before Start to share the Android network, including localhost and LAN endpoints. This choice applies to the guest shell. The app itself has Android Internet permission even while the guest is offline. The guest can connect to reachable IP addresses. The mirror lookup does **not** restrict outbound connections. Avoid untrusted code. End is for ordinary interactive sessions and cannot guarantee that detached jobs have stopped.

Android resolves mirror.math.princeton.edu at launch. The launcher accepts one validated IPv4 address. Inside Bash, `tiro-curl` passes it to curl with HTTPS and the original hostname for certificate verification. Try `tiro-curl -I "$TIRO_CORE/core.db"`. There is no general guest DNS or change to Pacman configuration. If DNS fails, start offline or retry on a working IPv4 network.

On LineageOS 23.2, an upgrade from the offline APK can retain an app-level network block even though Android grants INTERNET. If Online closes with UnknownHostException, check App info → Wi-Fi data usage → Allow network access for Tiro Arch Terminal. This setting persists across launches. Leave it off to keep the app blocked. Blocking the Android app is not a reliable way to stop a running guest, which uses a different UID. End the session first.

The [sample check](verify-sample.sh) downloads a specific Bash package and detached signature into a temporary directory under the guest home. It checks a known digest and the Arch Linux ARM build key fingerprint, then removes the test files. A retired mirror version will fail the test. No package gets installed. Repository databases may lack signatures, so do not treat a database download as package authentication.

End closes the session. Save work first. Leaving the app with Home can keep the process alive while the activity is cached. There is no persistent service or automatic restart. To retire the app, end sessions, revoke its Magisk grant and uninstall the APK. The separate Arch filesystem remains on the phone.

## Device checks

On the rooted LineageOS 23.2 test build, repeated launches reached Bash on ARM64 under UID and GID 65532 with only the tiro group. The working directory was /home/tiro. Verified local Pacman queries, Ctrl+C interrupting sleep and End closing the session. The final build ran four commands without retapping the edit field. Pacman cursor control sequences are filtered from plain output. No leftover guest processes were visible after End and Android Shell root access remained denied.

Version 0.2 upgraded in place on the test phone. Offline started by default under tiro with no supplementary groups. A direct HTTPS request with the mirror address supplied failed immediately in the offline session. End left no visible guest processes. Online launch failed at DNS resolution while the LineageOS app network block was active.
