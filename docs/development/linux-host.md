# Linux host checks on rooted LineageOS 23.2

Run `python3 -B scripts/diagnostics/check-linux-host.py` from this repository with one authorized USB phone. It reads the live kernel configuration and checks two device nodes without asking for root. Unknown flags require further inspection.

On the tested 9S Pro, the live 6.1.173 ARM64 configuration agreed with the signed kernel image for the namespace and swap options checked. Page size was 4096 bytes. Mount, IPC, UTS and network namespaces were present, while PID and user namespaces, System V IPC and devtmpfs were disabled. The kernel exposed cgroup2, devpts and overlay filesystems. Android reported about 6 GiB of swap. Kernel zRAM writeback was disabled.

## Runtime choice

- [DroidSpaces kernel requirements](https://github.com/ravindu644/Droidspaces-OSS/blob/main/Documentation/Kernel-Configuration.md) include PID namespaces. Root alone cannot supply the missing features. Kernel configuration changes can break compatibility with vendor modules. No kernel modification was tested.
- [Trierarch 0.6.1](https://github.com/Beauty114514/trierarch-app/blob/v0.6.1/docs/en/tutorials/05-desktops-chroot.md) supports chroot sessions. The [sample profile](https://github.com/Beauty114514/trierarch-app/blob/v0.6.1/docs/profiles/arch-chroot-hyprland-wayland-adreno.toml) starts the compositor as root. A chroot shares the phone kernel and is unsuitable as a security boundary. Keep personal files outside the test environment. Prefer a nonprivileged desktop session and minimal device access.
- The [stock OS PRoot experiment](trierarch.md) provides a comparison. Repeat on LineageOS before attributing any change to the runtime.

Both KGSL and renderD128 were present. Verify actual renderer, Vulkan compute, input, sound and cleanup from the chosen guest. The presence of a device node does not prove that an application can use it under enforcing SELinux.
