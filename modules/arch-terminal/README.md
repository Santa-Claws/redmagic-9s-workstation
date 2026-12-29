# Tiro Arch Terminal

An offline line-oriented Bash console for the [persistent ARM64 base](../../scripts/linux/arch-base/). Works with the fixed installation path and guest identity in that project. This is a PTY with a simple text interface. The display does not interpret terminal escape sequences. Use plain command output and avoid full-screen editors.

## Privileges and scope

The app asks Magisk to execute one packaged ARM64 launcher when Start is tapped. Its executable path comes from Android's native library directory. No command is taken from an Android intent. The APK declares no Internet permission or background service. Magisk authorization still trusts the whole app with root until the grant is revoked. Keep the signing key separate from the ROM and review the app before each update.

The launcher opens a PTY, creates a private network namespace, enters the fixed chroot, requests no-new-privileges and clears supplementary groups. It drops UID and GID to 65532 before starting the shell or forwarding terminal input. It mounts no Android files or devices. A chroot shares the kernel. It is unsuitable for hostile workloads or credentials. The active Android keyboard can see typed commands.

## Build

Use Linux, Go, JDK 17+, zip and Android SDK Build Tools with aapt2, d8, apksigner and zipalign on PATH. Set ANDROID_JAR to the absolute path to API 36 android.jar, ARCH_KEYSTORE to a dedicated private single-key app keystore and ARCH_PASSWORD_FILE to its private password file. The key and keystore must use the same password. Keep both outside this repository. Run `bash build.sh` in this directory. The script builds and verifies out/TiroArch.apk without contacting a device.

## Operation

Grant only Tiro Arch Terminal in Magisk. Leave Android Shell unprivileged. Tap Start, enter a command, then tap Send or use the keyboard action. Try `id`, `pwd`, `uname -m` and `pacman -Q bash glibc`. Network access and privileged package changes are intentionally unavailable.

End closes the session. Save work first. Leaving the app with Home can keep the process alive while the activity is cached. There is no persistent service or automatic restart. To retire the app, end sessions, revoke its Magisk grant and uninstall the APK. The separate Arch filesystem remains on the phone.

## Device checks

On the rooted LineageOS 23.2 test build, repeated launches reached Bash on ARM64 under UID and GID 65532 with only the tiro group. The working directory was /home/tiro. Verified local Pacman queries, Ctrl+C interrupting sleep and End closing the session. The final build ran four commands without retapping the edit field. Pacman cursor control sequences are filtered from plain output. No leftover guest processes were visible after End and Android Shell root access remained denied.
