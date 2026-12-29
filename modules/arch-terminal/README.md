# Tiro Arch Terminal

A line-oriented Bash console for the [persistent ARM64 base](../../scripts/linux/arch-base/). Works with the fixed installation path and guest identity in that project. This is a PTY with a simple text interface. The display does not interpret terminal escape sequences. Use plain command output and avoid full-screen editors.

## Privileges and scope

The app asks Magisk to execute one packaged ARM64 launcher when Start is tapped. Its executable path comes from Android's native library directory. No command is taken from an Android intent. The APK declares INTERNET for an optional HTTPS package test and has no background service. Magisk authorization still trusts the whole app with root until the grant is revoked. Keep the signing key separate from the ROM and review the app before each update.

The launcher opens a PTY, creates a private network namespace for every launch, enters the fixed chroot, requests no-new-privileges and clears supplementary groups. It drops UID and GID to 65532 before starting the shell or forwarding terminal input. It mounts no Android files or devices. A chroot shares the kernel. It is unsuitable for hostile workloads or credentials. The active Android keyboard can see typed commands.

## Build

Use Linux, Go, JDK 17+, zip and Android SDK Build Tools with aapt2, d8, apksigner and zipalign on PATH. Set ANDROID_JAR to the absolute path to API 36 android.jar, ARCH_KEYSTORE to a dedicated private single-key app keystore and ARCH_PASSWORD_FILE to its private password file. The key and keystore must use the same password. Keep both outside this repository. Run `bash build.sh` in this directory. The script builds and verifies out/TiroArch.apk without contacting a device.

## Operation

Grant only Tiro Arch Terminal in Magisk. Leave Android Shell unprivileged. Tap Start, enter a command, then tap Send or use the keyboard action. Try `id`, `pwd`, `uname -m` and `pacman -Q bash glibc`. All shells run offline. Privileged package changes remain unavailable.

## Optional trial session

Version 0.4 adds Trial Arch for the [isolated update trial](../../scripts/linux/arch-stage/). Select it before Start. End resets the selection to the original guest. Each guest has a separate persistent home. The mirror check runs only against the original base and selecting it clears the trial choice.

The launcher accepts a fixed mode and checks the trial installation marker against the reviewed archive digest. This identifies the installed build without validating all current files. Other builds must review and update the pinned digest before use. There is no fallback to the original guest if a requested trial is missing. Both guests use the same UID and kernel. Treat both as trusted workloads.

## Optional signed download check

Select Check signed Bash package, then tap Start. Android downloads about 1.8 MB from mirror.math.princeton.edu over HTTPS, using the app's own network permission. The option clears after the check. On LineageOS 23.2 an upgrade from an offline app can retain a network block. Check App info → Wi-Fi data usage → Allow network access for this app if DNS fails. This setting persists. Mobile data can remain disabled.

The app accepts fixed sizes for one package and its detached signature and refuses redirects. It sends the bytes over stdin after the launcher drops privileges. The [embedded verifier](verify-sample.sh) checks both SHA-256 digests and verifies the signature and signer fingerprint using the guest keyring. It uses a temporary directory under the guest home and removes it on normal exit or verification error. A retired package version will fail the test. No package is installed. No shared directory, listener, general guest networking or Pacman configuration change is involved.

End closes the session. Save work first. Leaving the app with Home can keep the process alive while the activity is cached. There is no persistent service or automatic restart. To retire the app, end sessions, revoke its Magisk grant and uninstall the APK. The separate Arch filesystem remains on the phone.

## Device checks

On the rooted LineageOS 23.2 test build, repeated launches reached Bash on ARM64 under UID and GID 65532 with only the tiro group. The working directory was /home/tiro. Verified local Pacman queries, Ctrl+C interrupting sleep and End closing the session. The final build ran four commands without retapping the edit field. Pacman cursor control sequences are filtered from plain output. No leftover guest processes were visible after End and Android Shell root access remained denied.

On version 0.2, enabling app network access restored Android DNS. The guest UID still received EPERM opening an IPv4 socket. Version 0.3 removes that mode. Its Android download and offline Arch verification passed on the phone with Bash 5.3.20-1. A subsequent offline session reported Bash 5.3.15-1, no remaining test directory and a failed direct HTTPS connection to the same mirror. A host adaptation of the verifier rejected a damaged package, a truncated signature and empty input.

Version 0.4 passed a trial → original → trial cycle. The trial reported Bash 5.3.20-1, 152 packages and a clean Pacman database check. End followed by Start selected the original Bash 5.3.15-1. The trial marker was absent there, survived in the trial home and was removed on the second trial visit. The optional signed download check passed again. No guest process remained after exit.
