// One-shot ARM64 Arch smoke test. No Android mounts, daemon or interactive shell.
package main

import (
	"context"
	"embed"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"syscall"
	"time"
)

//go:embed payload/*
var files embed.FS

func run() error {
	if os.Geteuid() != 0 || runtime.GOARCH != "arm64" {
		return fmt.Errorf("need ARM64 and chroot privilege")
	}
	base, err := os.MkdirTemp("/data/local", "tiro-check-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(base)
	for _, dir := range []string{"bin", "lib", "etc"} {
		if err = os.Mkdir(filepath.Join(base, dir), 0755); err != nil {
			return err
		}
	}
	for _, name := range []string{"bin/bash", "bin/id", "bin/uname", "etc/os-release", "lib/ld-linux-aarch64.so.1", "lib/libc.so.6", "lib/libreadline.so.8", "lib/libncursesw.so.6"} {
		data, err := files.ReadFile("payload/" + filepath.Base(name))
		if err != nil {
			return err
		}
		dest := filepath.Join(base, name)
		if err = os.WriteFile(dest, data, 0555); err != nil {
			return err
		}
		if err = os.Chmod(dest, 0555); err != nil {
			return err
		}
	}
	if err = os.Chmod(base, 0755); err != nil {
		return err
	}
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	if _, _, code := syscall.RawSyscall6(syscall.SYS_PRCTL, 38, 1, 0, 0, 0, 0); code != 0 {
		return code
	}
	ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, "/bin/bash", "--noprofile", "--norc", "-ec",
		`[[ $EUID == 65534 && ! -e /data && ! -e /proc && ! -e /dev ]] || exit 1
    read -r name </etc/os-release
    printf '%s, Bash %s\n' "$name" "$BASH_VERSION"
    /bin/id -u
    /bin/uname -m`)
	cmd.Dir = "/"
	cmd.Env = []string{"PATH=/bin", "LD_LIBRARY_PATH=/lib", "HOME=/", "LANG=C"}
	cmd.SysProcAttr = &syscall.SysProcAttr{Chroot: base, Credential: &syscall.Credential{Uid: 65534, Gid: 65534}, Cloneflags: syscall.CLONE_NEWNET}
	cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
	return cmd.Run()
}

func main() {
	syscall.Umask(0022)
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
