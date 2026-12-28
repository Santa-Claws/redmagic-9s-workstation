# Offline init_boot inspection

On the tested Android 16 tiro build, boot v4 carries the kernel only. The separate 8 MiB init_boot partition contains the generic ramdisk. This is specific to that build. Inspect both headers and your own release before choosing an image. [Magisk installation documentation](https://topjohnwu.github.io/Magisk/install.html) describes patching on the target device. [KernelSU LKM](https://kernelsu.org/guide/installation.html) adds kernel module compatibility requirements.

The [inspector](../../scripts/diagnostics/inspect-init-boot.py) reads local files and runs the LZ4 decoder. Use Python 3.10+, lz4 and trusted local inputs. It is specific to the ARM64 payloads in [Magisk v31.1](https://github.com/topjohnwu/Magisk/releases/tag/v31.1) and the legacy LZ4/newc layout. Get the expected original SHA-256 from an independently verified copy of the matching release. Verify the APK signer separately. Do not run on untrusted archives.

```sh
python3 -B scripts/diagnostics/inspect-init-boot.py "$ORIGINAL" "$PATCHED" "$APK" \
  --original-sha256 "$EXPECTED_SHA256"
```

It checks the original digest, APK digest, boot header, ramdisk file contents, embedded init backup, removal list, Magisk flags and ARM64 binaries. It does not validate all file metadata, signature chain, active slot or update state.

On this build Magisk selected the metadata partition for pre-init storage. After rebooting the unmodified image, the live mapping still matched. To repeat this comparison, pass `--metadata-target` with the absolute block path returned by `adb -d shell readlink /dev/block/by-name/metadata` on the same phone. The inspector itself stays offline. Omit this option for other layouts and verify their pre-init mapping separately. Never publish your images, signing material or device dumps.

**A content check is insufficient for flashing.** The test patch changed the ramdisk and retained the original AVB hash descriptor. Independent avbtool verification of the original succeeded and the modified image failed its digest check. [Android Verified Boot](https://android.googlesource.com/platform/external/avb/+/master/README.md) permits verification errors in the unlocked state. Actual firmware behavior and bootability remain unverified. Keep the original image and a tested path back to bootloader Fastboot. Do not disable verification, relock or change slots to address this result.

## Bootloader observations on the test build

Bootloader Fastboot reported two slots and no snapshot update in progress. The generic `has-slot:init_boot` query returned “Variable Not found” even though Android exposed both partition names and Fastboot reported 0x800000 bytes for each explicit partition. An unsupported query does not establish that the partitions are absent.

For another device, check the active slot, its successful and unbootable flags, the current snapshot state, and the explicit partition type and size. Repeat after updates. Neither a matching size nor a slot marked successful proves that a changed image will boot.
