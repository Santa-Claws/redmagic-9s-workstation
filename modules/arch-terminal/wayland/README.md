# Tiro Wayland test

In a diagnostic build of Tiro Arch Terminal 0.8, end any current terminal session. Choose **Wayland grid** to test pointer mapping without graphics device access. Choose **Wayland GPU → Run** to try the GLES scene. Tap or drag across the sky to reposition the sun. The mountains obscure it when it moves below the skyline. End session, Back or Home closes the activity. A new launch starts a fresh client.

## Data path

The launcher creates private network and mount namespaces and uses the separate Arch trial. It drops to UID and GID 65532 before unpacking or running the programs. Both modes use the same libwayland client/server pair over an inherited Unix socket pair. There is no public socket, background service or network listener.

The grid draws a target in software. In the GPU variant, a surfaceless EGL client accepts only an FD750 or Adreno renderer, renders a triangle with a fragment shader, and reads back RGBA pixels. This variant uses the same temporary mounts and checksummed third-party Mesa build as the [GPU test](../README.md). The desktop does not get persistent GPU access.

The client commits one 480 × 288 XRGB8888 wl_shm buffer. The server checks the format and size, copies the pixels to an Android process pipe and sends wl_buffer.release. Android tracks one finger and converts press, motion and release to Wayland pointer events. A gesture must start on the image. Once pressed, movement is clamped to the image edges. Cancellation releases the button at the last position. One frame can be in flight. The queue keeps the latest unsent position and preserves the final release. The client redraws on press and each delivered movement. The frame counter includes the initial frame and release updates. It measures received frames, not display refresh rate.

This is a private single-client test harness. It has no XDG shell, window management, keyboard, multitouch, frame pacing or direct DMA-BUF presentation. It cannot host arbitrary applications or Hyprland. A client disconnect ends the server. A closed input pipe stops the server and disconnects its client. Do not expose this minimal protocol implementation to untrusted applications.

## Build and test

For the optional Wayland build set TIRO_WAYLAND_DIR to a private directory with wl-sdk/usr. Populate include/ and the C runtime files lib/Scrt1.o, lib/libc.so.6 and lib/ld-linux-aarch64.so.1 from the reviewed ARM64 trial image. Add headers and the versioned client and server shared libraries from the signature-verified Arch Linux ARM wayland 1.26.0-1 package. The build checks both library digests. Use an absolute path. Set the other GPU and EGL options from the terminal README for the scene. Without TIRO_WAYLAND_DIR, neither demo is built.

Run the grid test from this directory on a Linux host with the Wayland development libraries. No system compositor is needed.

```bash
d=$(mktemp -d)
for side in client server; do
    cc -Wall -Werror -O2 "$side.c" -lwayland-"$side" -o "$d/$side"
done
python3 -B test.py "$d"
```

## Observations

On the LineageOS 23.2 test phone, Android-injected taps moved the grid target to three positions verified through screen captures. A tap outside the grid had no effect. In the GPU scene, captures verified that taps moved the sun left and right. Both processes ran as UID 65532. End session and Home stopped both. The normal trial shell had no diagnostic devices or temporary display executables afterwards. The owner confirmed physical taps in 0.7.2.

In 0.8, captures from a 3.5-second injected horizontal swipe showed the sun at x positions 130, 211, 290 and 351 before release, then 400 after release. A 135 ms reverse swipe ended at 102 as expected. The grid also followed a diagonal swipe and clamped at the top edge. The host test checks 100 consecutive motion updates in one press. Physical drag feel, external devices and sustained frame rates remain untested.
