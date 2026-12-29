# One-shot Arch Linux ARM chroot test

The tested LineageOS 23.2 phone ran Bash 5.3.15 and reported UID 65534 and aarch64. This demonstrates native execution using a small subset of the Arch Linux ARM system. It does not test a complete distribution, package management, GPU or desktop support.

## Prepare on Linux

Use Python 3.11 or newer and Go with ARM64 Linux cross-compilation support. Obtain the generic AArch64 archive from [Arch Linux ARM](https://archlinuxarm.org/about/downloads) and verify the publisher's detached signature independently before building. The installer archive changes over time. This build accepts only the reviewed August 2026 archive. Recheck the signature, contents and library versions before adapting to any newer snapshot.

```sh
python3 -B scripts/linux/arch-probe/build.py "$ARCHIVE" /tmp/arch-probe-arm64
```

The script checks the archive digest, copies eight regular files into a temporary build directory, runs go vet and cross-compiles a static ARM64 executable. No device commands run during the build. Do not commit the binary or its embedded third-party files.

## Scope and limitations

The launcher requires root to create a temporary directory under /data/local, create a network namespace and enter the chroot. It requests no mounts. Before executing guest code it sets no-new-privileges and runs the guest with UID and GID 65534 and no supplementary groups. The guest checks for the absence of /data, /proc and /dev, reads the distribution name, then prints the Bash version, UID and machine architecture. The command has an eight-second timeout. Normal exit removes the temporary tree. Verify cleanup after interruptions.

A chroot shares the Android kernel. Network separation and reduced privileges do not make it a general security sandbox. Use trusted code only. The test does not require persistent root for any desktop app. If using an authorized USB lab host with a temporary Magisk grant for Shell, disconnect other debugging clients, keep wireless debugging off, verify the staged binary against the build, then remove the binary and revoke the grant immediately after the test.
