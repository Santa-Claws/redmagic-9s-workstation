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

Select **Check signed Bash package via Android**, then tap **Start**. For per-app VPN routing, select **Tiro Arch Terminal** for this download. The Arch shell stays offline. Tiro Desktop has a separate app setting for its PRoot sessions. See the [Arch network audit](../../docs/development/arch-network.md).

Android downloads about 1.8 MB from mirror.math.princeton.edu over HTTPS, using the app's own network permission. The option clears after the check. On LineageOS 23.2 an upgrade from an offline app can retain a network block. Check App info → Wi-Fi data usage → Allow network access for this app if DNS fails. This setting persists. Mobile data can remain disabled.

The app accepts fixed sizes for one package and its detached signature and refuses redirects. It sends the bytes over stdin after the launcher drops privileges. The [embedded verifier](verify-sample.sh) checks both SHA-256 digests and verifies the signature and signer fingerprint using the guest keyring. It uses a temporary directory under the guest home and removes it on normal exit or verification error. A retired package version will fail the test. No package is installed. No shared directory, listener, general guest networking or Pacman configuration change is involved.

End closes the session. Save work first. Leaving the app with Home can keep the process alive while the activity is cached. There is no persistent service or automatic restart. To retire the app, end sessions, revoke its Magisk grant and uninstall the APK. The separate Arch filesystem remains on the phone.

## Device checks

On the rooted LineageOS 23.2 test build, repeated launches reached Bash on ARM64 under UID and GID 65532 with only the tiro group. The working directory was /home/tiro. Verified local Pacman queries, Ctrl+C interrupting sleep and End closing the session. The final build ran four commands without retapping the edit field. Pacman cursor control sequences are filtered from plain output. No leftover guest processes were visible after End and Android Shell root access remained denied.

On version 0.2, enabling app network access restored Android DNS. The guest UID still received EPERM opening an IPv4 socket. Version 0.3 removes that mode. Its Android download and offline Arch verification passed on the phone with Bash 5.3.20-1. A subsequent offline session reported Bash 5.3.15-1, no remaining test directory and a failed direct HTTPS connection to the same mirror. A host adaptation of the verifier rejected a damaged package, a truncated signature and empty input.

Version 0.4 passed a trial → original → trial cycle. The trial reported Bash 5.3.20-1, 152 packages and a clean Pacman database check. End followed by Start selected the original Bash 5.3.15-1. The trial marker was absent there, survived in the trial home and was removed on the second trial visit. The optional signed download check passed again. No guest process remained after exit.

## Optional graphics probe in 0.6.2

The default build omits GPU access. The diagnostic build shows **GPU test** while idle. Tap it and confirm Run to execute a fixed offline test against the trial. It never launches an interactive GPU shell. The launcher creates private mount and network namespaces, uses temporary filesystems for /tmp, /proc and /dev and binds only kgsl-3d0, dma_heap/system, null and urandom. The temporary /proc contains a single memory information snapshot. The test runs under UID 65532 with no supplementary groups and no new privileges. The payload is unpacked after the privilege drop. A GPU driver is still sensitive native code and can hang the phone. Keep normal sessions separate. To remove the diagnostic option install a signed standard build with the same or higher version code.

For the optional build set TIRO_GPU_DIR to the private [Vulkan staging directory](../../scripts/linux/arch-stage/). The local inputs are the pinned vulkan.sha256 and distro/ package pairs. Under sdk/usr use include/ from Arch ARM vulkan-headers 1:1.4.370.0-1 and lib/ containing Scrt1.o, libc.so.6 and ld-linux-aarch64.so.1 from the candidate plus libvulkan.so.1.4.370 from the signed loader package. Review the inputs and verify package signatures before extracting. The build uses glslc, Python 3, Clang and LLD. No GPU packages are fetched by the build.

With TIRO_GPU_DIR set, the default probe driver is Arch ARM Turnip. TIRO_TURNIP=trierarch selects the checksum-pinned third-party driver from the local Trierarch 0.6.1 release package and the private compat/libdisplay-info.so.3 library. This driver lacks an Arch signature. The packer uses a relocatable ICD manifest with the matching API version. It omits the distro Turnip binary and implicit layers in this mode. No global library links, Pacman changes, Android permission changes or persistent mounts are required.

### Earlier 0.5.2 trial results on LineageOS 23.2

With the KGSL-only GPU path the signed Arch driver failed physical-device enumeration. The Trierarch driver reported Turnip Adreno 750, Mesa 27.0.0-arch1.91 and Vulkan 1.4.363. The [compute check](../../benchmarks/vulkan/check.c) dispatched a shader and compared every output on the CPU. Two separate runs each passed 65,536 of 65,536 words. A normal trial shell between tests could see neither the GPU node nor the temporary executable or driver. SELinux remained enforcing. No guest processes remained visible after exit.

The driver reported missing DMA heap/ION access and a failed system memory query. External memory sharing, OpenGL, Wayland presentation, compositor acceleration and sustained performance remain unverified. The Vulkan version is the guest driver's report. Android reported 1.3.128 separately.

### Graphics and buffer tests in 0.6.2

Select **GPU test → Run** in the diagnostic build while no shell is active. The [offscreen test](../../benchmarks/vulkan/offscreen.c) uses Vulkan dynamic rendering to clear four colored regions in an RGBA image. It copies the image to a linear exportable buffer, releases ownership and waits for queue completion. In 0.9.1 the child closes its copy of the exported descriptor before exec. The new reader receives the DMA-BUF via SCM_RIGHTS on a private Unix socket, maps it and checks every pixel with CPU access synchronization. This exercises a shared readback buffer. It does not pass the image directly to an Android surface.

For the optional OpenGL ES test set TIRO_EGL=1 alongside TIRO_TURNIP=trierarch. The additional inputs under TIRO_GPU_DIR are the reviewed mesa-1:27.0.0-91-aarch64.pkg.tar.xz, egl.sha256 and the signed libglvnd, llvm-libs and lm_sensors packages and signatures under distro/. Generate the manifest in the order those three appear in Pacman's mesa, vulkan-freedreno, vulkan-tools and mesa-utils plan using stage.verify. The SDK also needs the libglvnd EGL/GLES2/KHR headers, libc development headers and libEGL.so.1.1.0 and libGLESv2.so.2.1.0. The payload runs in a temporary filesystem capped at 320 MiB. The published source includes no driver binaries.

The [GLES test](../../benchmarks/vulkan/egl-test.c) draws a triangle covering the viewport, checks a quadrant shader on a 64 × 64 grid and renders a [480 × 200 sunset](../../benchmarks/vulkan/preview.frag). The Android app decodes the single frame from the probe pipe into a bitmap. This uses CPU readback. No frame is needed on shared storage.

Two runs on the test phone each passed all 65,536 compute words, 16,384 shared Vulkan pixels and 4,096 GLES pixels. Turnip reported Vulkan 1.4.363. EGL 1.5 reported FD750 and OpenGL ES 3.2. The sunset was visible in Android. Both earlier memory warnings cleared. Mesa still warned that it could not retrieve device information. Both normal shells started without the diagnostic GPU nodes or memory snapshot after exit. Wayland presentation, accelerated Hyprland and sustained frame rate remain untested in this environment.

On the ARM64 phone, the 0.9.1 socket transfer passed all 16,384 pixels. Compute and GLES also passed. Mesa still reported a device information warning. This tests descriptor transport between two guest processes. Wayland DMA-BUF feedback, compositor import and direct Android presentation remain unverified.

Run the transport regression from the repository root with `cc -Wall -Werror benchmarks/vulkan/test-transfer.c -o /tmp/tiro-test-transfer && /tmp/tiro-test-transfer` in a private test environment. It checks descriptor lifetime, close-on-exec, missing ancillary data and peer disconnect.

## Vulkan reimport in 0.9.4

The consumer verifies the original buffer, ends CPU access and imports a duplicate of the received descriptor into a fresh Vulkan device. Both processes create matching dedicated storage buffers with transfer-destination usage. The consumer intersects the available memory types with the descriptor properties, acquires external ownership and dispatches a [compute shader](../../benchmarks/vulkan/transform.comp) that inverts RGB while preserving alpha. After releasing the buffer and waiting for the queue, the CPU checks all 16,384 modified pixels using the original descriptor. No CPU writes are used to produce the transformed pixels.

The FD750 surfaceless EGL display did not advertise EGL_EXT_image_dma_buf_import during the initial test. The regular GLES preview remains independent of that extension. Successful Vulkan buffer import does not establish that an EGL compositor can sample a Wayland image. Format modifiers, image import and direct Android presentation remain separate tests.

## Wayland tests in 0.9

See [Wayland grid, GPU scene and Weston sample](wayland/) for the optional test clients, build inputs, temporary access and verified behavior.
