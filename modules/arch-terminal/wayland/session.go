package main

import (
	"bytes"
	"context"
	_ "embed"
	"os"
	"os/exec"
	"syscall"
	"time"
)

//go:embed wayland.tar.gz
var waylandArchive []byte

func mountWayland(base string) {
	check(syscall.Unshare(syscall.CLONE_NEWNS))
	check(syscall.Mount("", "/", "", syscall.MS_REC|syscall.MS_PRIVATE, ""))
	fi, err := os.Lstat(base + "/tmp")
	check(err)
	require(fi.IsDir() && fi.Sys().(*syscall.Stat_t).Uid == 0, "Unsafe tmp")
	check(syscall.Mount("tmpfs", base+"/tmp", "tmpfs", syscall.MS_NOSUID|syscall.MS_NODEV, "size=8m,mode=0700,uid=65532,gid=65532"))
}

func runWayland(gpu, weston bool) {
	check(os.Chdir("/tmp"))
	env := []string{"HOME=/tmp", "XDG_RUNTIME_DIR=/tmp", "PATH=/usr/bin:/bin", "LANG=C", "LD_LIBRARY_PATH=/lib"}
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	archives := [][]byte{waylandArchive}
	if gpu {
		archives = append(archives, payload)
	}
	for _, archive := range archives {
		unpack := exec.CommandContext(ctx, "/usr/bin/tar", "--no-same-owner", "-xzf", "-")
		unpack.Stdin = bytes.NewReader(archive)
		unpack.Stderr = os.Stderr
		unpack.Stdout = os.Stderr
		unpack.Env = env
		check(unpack.Run())
	}
	env[4] = "LD_LIBRARY_PATH=/tmp:/lib"
	if gpu {
		env[4] = "LD_LIBRARY_PATH=/tmp:/tmp/usr/lib:/lib"
		env = append(env, "TIRO_GLES=1", "MESA_SHADER_CACHE_DISABLE=true", "__EGL_VENDOR_LIBRARY_FILENAMES=/tmp/usr/share/glvnd/egl_vendor.d/50_mesa.json", "LIBGL_DRIVERS_PATH=/tmp/usr/lib/dri", "MESA_LOADER_DRIVER_OVERRIDE=kgsl", "GALLIUM_DRIVER=freedreno")
	}
	if weston {
		env = append(env, "TIRO_WESTON=1")
	}
	check(syscall.Exec("/tmp/server", []string{"server"}, env))
}
