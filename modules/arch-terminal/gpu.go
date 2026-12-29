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
	for _, sub := range []string{"/dev", "/tmp"} {
		info, err := os.Lstat(base + sub)
		check(err)
		require(info.IsDir() && info.Sys().(*syscall.Stat_t).Uid == 0, "Unsafe mount point")
	}
	check(syscall.Mount("tmpfs", base+"/tmp", "tmpfs", syscall.MS_NOSUID|syscall.MS_NODEV, "size=96m,uid=65532,gid=65532,mode=0700"))
	check(syscall.Mount("tmpfs", base+"/dev", "tmpfs", syscall.MS_NOSUID|syscall.MS_NOEXEC, "size=64k,mode=0755"))
	for _, node := range []string{"/dev/null", "/dev/urandom", "/dev/kgsl-3d0"} {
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
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, "/bin/bash", "--noprofile", "--norc", "-ec", `
set -o pipefail
[[ $EUID == 65532 && ! -e /proc/self && ! -e /data && -c /dev/kgsl-3d0 ]]
tar --no-same-owner -xzf -
export LD_LIBRARY_PATH=/tmp/usr/lib:/lib
export VK_DRIVER_FILES=/tmp/usr/share/vulkan/icd.d/freedreno_icd.json
export VK_LOADER_DEBUG=error,warn
export XDG_RUNTIME_DIR=/tmp
export MESA_SHADER_CACHE_DISABLE=true
/tmp/usr/bin/vulkaninfo --summary 2>&1 | grep -Ei 'error|failed|warning|driverName|driverInfo|deviceName|apiVersion|GPU[0-9]|vendorID|Adreno|kgsl|denied|not found'
/tmp/compute
`)
	cmd.Stdin = bytes.NewReader(payload)
	cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
	cmd.Env = []string{"HOME=/tmp", "PATH=/usr/bin:/bin", "LD_LIBRARY_PATH=/lib", "LANG=C"}
	cmd.SysProcAttr = &syscall.SysProcAttr{Setsid: true, Pdeathsig: syscall.SIGKILL}
	check(cmd.Run())
}
