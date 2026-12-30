# Tiro Wayland test

In a diagnostic build of Tiro Arch Terminal 0.9, end any current terminal session. Choose **Wayland grid** to test pointer mapping without graphics device access. Choose **Wayland GPU → Run** to try the GLES scene. Tap or drag across the sky to reposition the sun. The mountains obscure it when it moves below the skyline. Choose **Weston** for an animated software window from Arch. This runs the weston-simple-shm sample application without the Weston desktop or compositor. The sample has no touch controls. End session, Back or Home closes the activity. A new launch starts a fresh client.

## Data path

The launcher creates private network and mount namespaces and uses the separate Arch trial. It drops to UID and GID 65532 before unpacking or running the programs. All three modes use libwayland over an inherited Unix socket pair. There is no public socket, background service or network listener.

The grid draws a target in software. In the GPU variant, a surfaceless EGL client accepts only an FD750 or Adreno renderer, renders a triangle with a fragment shader, and reads back RGBA pixels. This variant uses the same temporary mounts and checksummed third-party Mesa build as the [GPU test](../README.md). The desktop does not get persistent GPU access.

In the two interactive modes the client commits one 480 × 288 XRGB8888 wl_shm buffer. The server checks the format and size, copies the pixels to an Android process pipe and sends wl_buffer.release. Android tracks one finger and converts press, motion and release to Wayland pointer events. A gesture must start on the image. Once pressed, movement is clamped to the image edges. Cancellation releases the button at the last position. One frame can be in flight. The queue keeps the latest unsent position and preserves the final release. The client redraws on press and each delivered movement. The frame counter includes the initial frame and release updates. It measures received frames, not display refresh rate.

The Weston sample uses a minimal XDG shell v1 implementation. The server assigns one top-level window, sends its initial configuration and waits for acknowledgment. The first WL02 header specifies the fixed buffer dimensions in big-endian 32-bit words. Each frame repeats the header and carries tightly packed XRGB pixels. Android sends four zero bytes after scheduling the frame, allowing the server to send the pending Wayland frame callback. This limits the queue without measuring when the panel actually displayed the frame. The sample runs without GPU access.

This private harness supports only the selected clients. It lacks general window management, resizing, keyboard input, multitouch and direct DMA-BUF presentation. It cannot host arbitrary applications or Hyprland. A client disconnect ends the server. A closed input pipe stops the server and disconnects its client. Do not expose this minimal protocol implementation to untrusted applications.

## Build and test

For the optional Wayland build set TIRO_WAYLAND_DIR to a private directory with wl-sdk/usr. Populate include/ and the C runtime files lib/Scrt1.o, lib/libc.so.6 and lib/ld-linux-aarch64.so.1 from the reviewed ARM64 trial image. Add headers and the versioned client and server shared libraries from the signature-verified Arch Linux ARM wayland 1.26.0-1 package. The build checks both library digests. Use an absolute path. Set the other GPU and EGL options from the terminal README for the scene. Without TIRO_WAYLAND_DIR, all three tests are omitted.

The optional Weston button requires an additional file at `$TIRO_WAYLAND_DIR/weston-simple-shm`. We extracted only `usr/bin/weston-simple-shm` from the signature-verified Arch Linux ARM package `weston-16.0.93-1-aarch64.pkg.tar.xz`. Verify package provenance before extraction. The build checks the executable digest.

| Input | SHA-256 |
| --- | --- |
| Signed package | `dc497e42916d14ab215643d15ae7399f51bb447df4d74cd478b5f8afda84c32a` |
| ARM64 executable | `eaa04c4e2e0a97e896d95e94492f9680d54b35e34a2e7d647949e04847269b30` |

Both builds need pkg-config, wayland-protocols and wayland-scanner to generate the XDG bindings. Run the host checks from this directory with a C compiler, Python 3, Wayland development libraries and weston-simple-shm in PATH. No system compositor is needed.

```bash
bash test-host.sh
```

## Observations

On the LineageOS 23.2 test phone, Android-injected taps moved the grid target to three positions verified through screen captures. A tap outside the grid had no effect. In the GPU scene, captures verified that taps moved the sun left and right. Both processes ran as UID 65532. End session and Home stopped both. The normal trial shell had no diagnostic devices or temporary display executables afterwards. The owner confirmed physical taps in 0.7.2.

In 0.8, captures from a 3.5-second injected horizontal swipe showed the sun at x positions 130, 211, 290 and 351 before release, then 400 after release. A 135 ms reverse swipe ended at 102 as expected. The grid also followed a diagonal swipe and clamped at the top edge. The host test checks 100 consecutive motion updates in one press. The owner confirmed smooth single-finger dragging.

In 0.9 the host Weston test observed eight distinct frames, checked that frames paused while waiting for acknowledgment and verified clean server exit. The phone displayed two different 256 × 256 frames at counts 490 and 600. Both server and sample ran as UID 65532. End session and Home each stopped both processes in separate runs. The grid still rejected taps in the margin, and the GPU scene tracked a swipe through four measured positions before release. External devices and sustained performance remain untested.

## Nested Hyprland compatibility

The ARM64 trial plan selected Hyprland 0.57.2-6 and Aquamarine 0.16.0-2. The verified Aquamarine package (SHA-256 `3dfe809ae12b045a3fab8eb81c7595973c9b917be5f4740b789f7c6fcd724c3b`) contains diagnostics for missing protocols and DMA-BUF feedback failures. The [upstream Wayland backend](https://github.com/hyprwm/aquamarine/blob/v0.16.0/src/backend/Wayland.cpp#L80-L150) binds the following versions and checks that all five globals were acquired.

| Global | Aquamarine binding | Weston sample mode |
| --- | --- | --- |
| wl_compositor | 6 | 1 |
| xdg_wm_base | 6 | 1 |
| wl_seat | 9 | Absent |
| wl_shm | 1 | Available |
| zwp_linux_dmabuf_v1 | 4 | Absent |

The current server cannot host this nested backend. Simply advertising higher versions would leave requests unimplemented. The [feedback handler](https://github.com/hyprwm/aquamarine/blob/v0.16.0/src/backend/Wayland.cpp#L389-L435) also looks up a DRM device. Android exposes renderD128 and card0 under msm_drm on the test phone. Directory visibility proves neither guest access nor buffer compatibility. No DRM device was added to the trial.

Before attempting a full desktop, compare a mature nested compositor with the Android-specific backend previously used by Trierarch. Test actual buffer exchange and input separately. Keep Android in control of display modes and avoid exposing the primary display node to the guest.
