# Termux for the Android Owner

The base [Termux app on F-Droid](https://f-droid.org/en/packages/com.termux/) provides a terminal with its own Android app UID. We selected the suggested stable 0.118.3 release as of 2027-01-01. The beta channel is separate. Termux targets SDK 28. Treat shared file access carefully and leave external command execution, plug-ins, root and storage access off unless needed. Termux and its plug-ins share a UID. Choose one [distribution and signing key for the whole family](https://github.com/termux/termux-app#installation). Keep a copy of important work outside the app before removing it or changing sources.

## Verify the release locally

Use a private directory outside Git. Download [entry.jar](https://f-droid.org/repo/entry.jar), [index-v2.json](https://f-droid.org/repo/index-v2.json) and [com.termux_1002.apk](https://f-droid.org/repo/com.termux_1002.apk) over HTTPS. Use JDK 17 or newer, Python 3, apksigner and aapt2 from a trusted local Android build or SDK.

```sh
python3 -IB scripts/linux/termux-owner/test_verify.py
python3 -IB scripts/linux/termux-owner/verify.py "$PRIVATE_DOWNLOAD_DIRECTORY"
```

The verification code has no device or network operations. Java reads the signed bytes through JarFile and verifies the signer against the [F-Droid main repository certificate](https://f-droid.org/docs/Release_Channels_and_Signing_Keys/). The F-Droid repository uses a self-signed certificate. We pin the complete encoded certificate by SHA-256. The January snapshot's content signature used SHA256withRSA. Standard Java signature algorithm restrictions stay in place.

The verifier checks the [signed index](https://f-droid.org/docs/All_our_APIs/) before parsing it. It rejects snapshots before the review, more than five minutes in the future, older than seven days or older than their stated maximum age. It requires the same package, release channel, signing key, filename, exact size, digest, version, SDK pair and ARM64 support. It also verifies APK v2 and v3 signatures. If a repository refresh splits the two index downloads, fetch both again together. A new stable release requires a manual review of the pins. A signature establishes origin and byte integrity. It gives no assurance against every vulnerability or a malicious upstream build.

## Owner trial

On the tested Android 16 phone we found no Termux installation, shared UID record or plug-in. After the normal Owner install without grant flags, the installed base APK matched the verified download. Bash launched from the icon, `uname -m` returned `aarch64` and `id -u` matched the ordinary app UID. Exiting the shell returned to Home.

Android reported shared read/write storage and notifications ignored. No special permission, battery exemption or Magisk approval was given. The normal ability to request an exemption is separate from an active exemption. No SSH server, start-on-boot component or storage bridge was configured. The [network snapshot](../../../docs/development/arch-network.md) covers UID membership only.

For rollback use Android app info to uninstall Termux after copying any wanted files. Android will remove its private home and packages. The independent Tiro Arch Terminal, Arch chroot and Tiro Desktop are separate installations.
