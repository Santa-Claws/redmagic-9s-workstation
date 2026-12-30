// Optional diagnostic build only.
package main

import (
	"bytes"
	"context"
	_ "embed"
	"fmt"
	"os"
	"os/exec"
	"syscall"
	"time"
)

//go:embed gpu.tar.gz
var payload []byte

func gpuMounts(base string) {
	check(syscall.Unshare(syscall.CLONE_NEWNS))
	check(syscall.Mount("", "/", "", syscall.MS_REC|syscall.MS_PRIVATE, ""))
	for _, sub := range []string{"/dev", "/tmp", "/proc"} {
		info, err := os.Lstat(base + sub)
		check(err)
		require(info.IsDir() && info.Sys().(*syscall.Stat_t).Uid == 0, "Unsafe mount point")
	}
	check(syscall.Mount("tmpfs", base+"/tmp", "tmpfs", syscall.MS_NOSUID|syscall.MS_NODEV, "size=320m,uid=65532,gid=65532,mode=0700"))
	check(syscall.Mount("tmpfs", base+"/dev", "tmpfs", syscall.MS_NOSUID|syscall.MS_NOEXEC, "size=64k,mode=0755"))
	// Mesa queries memory at startup. Expose a snapshot, never Android's process tree.
	check(syscall.Mount("tmpfs", base+"/proc", "tmpfs", syscall.MS_NOSUID|syscall.MS_NOEXEC|syscall.MS_NODEV, "size=64k,mode=0755"))
	mem, err := os.ReadFile("/proc/meminfo")
	check(err)
	check(os.WriteFile(base+"/proc/meminfo", mem, 0444))
	check(os.Mkdir(base+"/dev/dma_heap", 0755))
	for _, node := range []string{"/dev/null", "/dev/urandom", "/dev/kgsl-3d0", "/dev/dma_heap/system"} {
		info, err := os.Lstat(node)
		check(err)
		require(info.Mode()&os.ModeCharDevice != 0, "Unexpected device")
		check(os.WriteFile(base+node, nil, 0600))
		check(syscall.Mount(node, base+node, "", syscall.MS_BIND, ""))
	}
}

func gpuTest() {
	fmt.Println("Offline Vulkan check / UID 65532")
	check(os.Chdir("/tmp"))
	ctx, cancel := context.WithTimeout(context.Background(), 40*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, "/bin/bash", "--noprofile", "--norc", "-ec", `
set -o pipefail
[[ $EUID == 65532 && ! -e /proc/self && ! -e /data && -c /dev/kgsl-3d0 && -c /dev/dma_heap/system && -s /proc/meminfo ]]
tar --no-same-owner -xzf -
export LD_LIBRARY_PATH=/tmp/usr/lib:/lib
export VK_DRIVER_FILES=/tmp/usr/share/vulkan/icd.d/freedreno_icd.json
export VK_LOADER_DEBUG=error,warn
export XDG_RUNTIME_DIR=/tmp
export MESA_SHADER_CACHE_DISABLE=true
/tmp/usr/bin/vulkaninfo --summary 2>&1 | grep -Ei 'error|failed|warning|driverName|driverInfo|deviceName|apiVersion|GPU[0-9]|vendorID|Adreno|kgsl|denied|not found'
/tmp/compute
if [[ -x /tmp/egl-test ]]; then
    export __EGL_VENDOR_LIBRARY_FILENAMES=/tmp/usr/share/glvnd/egl_vendor.d/50_mesa.json
    export LIBGL_DRIVERS_PATH=/tmp/usr/lib/dri
    export MESA_LOADER_DRIVER_OVERRIDE=kgsl GALLIUM_DRIVER=freedreno
    /tmp/egl-test 3>/tmp/frame
    printf 'TIRO_FRAME_1\n'
    base64 -w0 /tmp/frame
    printf '\n'
fi
`)
	cmd.Stdin = bytes.NewReader(payload)
	cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
	cmd.Env = []string{"HOME=/tmp", "PATH=/usr/bin:/bin", "LD_LIBRARY_PATH=/lib", "LANG=C"}
	cmd.SysProcAttr = &syscall.SysProcAttr{Setsid: true, Pdeathsig: syscall.SIGKILL}
	check(cmd.Run())
}
