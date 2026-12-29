// Offline only. Does not start services, mount Android paths or accept guest commands.
package main

import (
	"context"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"syscall"
	"time"
)

const base = "/data/local/tiro-arch"
const guest = base + "/rootfs"

func install() {
	exe, err := os.Executable()
	check(err)
	src, err := os.Open(filepath.Join(filepath.Dir(exe), "arch.tar.gz"))
	check(err)
	defer src.Close()
	info, err := src.Stat()
	check(err)
	need(info.Mode().IsRegular(), "expected archive file")
	check(os.Mkdir(base, 0700)) // Never overwrite an existing tree.
	done := false
	defer func() {
		if !done {
			check(os.RemoveAll(base))
		}
	}()
	copy := verifiedCopy(src, base)
	defer copy.Close()
	check(os.Mkdir(guest, 0755))
	root, err := os.OpenRoot(guest)
	check(err)
	defer root.Close()
	extract(root, copy)
	configure(root, true)
	check(os.WriteFile(base+"/source.sha256", []byte(digest+"\n"), 0600))
	done = true
}

func session(mode string) {
	data, err := os.ReadFile(base + "/source.sha256")
	check(err)
	need(string(data) == digest+"\n", "unknown installation")
	runtime.LockOSThread()
	defer runtime.UnlockOSThread()
	const noNewPrivs = 38
	if _, _, e := syscall.RawSyscall6(syscall.SYS_PRCTL, noNewPrivs, 1, 0, 0, 0, 0); e != 0 {
		panic(e)
	}
	script := `set -eu
 [[ $EUID == 65532 && ! -e /data && ! -e /proc/self && ! -e /dev/block ]]
 [[ $(id -un) == tiro && $(uname -m) == aarch64 ]]
 source /etc/os-release
 [[ $ID == archarm ]]
 printf 'OS=%s UID=%s arch=%s shell=%s\n' "$NAME" "$EUID" "$(uname -m)" "$BASH_VERSION"
 pacman -Q bash pacman glibc
 [[ ! -w /etc/passwd && -w $HOME && $PWD == "$HOME" ]]
 `
	if mode == "write" {
		script += `umask 077; set -C; printf 'tiro-session-ok\n' > .probe; echo "Saved home marker"`
	} else {
		script += `read -r mark <.probe; [[ $mark == tiro-session-ok ]]; rm -- .probe; echo "Read and removed home marker"`
	}
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, "/bin/bash", "--noprofile", "--norc", "-ec", script)
	cmd.Dir = "/home/tiro"
	cmd.Env = []string{"PATH=/usr/bin:/bin", "HOME=/home/tiro", "LANG=C", "USER=tiro"}
	cmd.SysProcAttr = &syscall.SysProcAttr{Chroot: guest, Credential: &syscall.Credential{Uid: guestID, Gid: guestID}, Cloneflags: syscall.CLONE_NEWNET}
	cmd.Stdout, cmd.Stderr = os.Stdout, os.Stderr
	check(cmd.Run())
}

func main() {
	defer func() {
		if e := recover(); e != nil {
			fmt.Fprintln(os.Stderr, e)
			os.Exit(1)
		}
	}()
	syscall.Umask(0022)
	need(runtime.GOARCH == "arm64" && os.Geteuid() == 0 && len(os.Args) == 2, "expected root ARM64 and one operation")
	switch os.Args[1] {
	case "install":
		install()
	case "write", "read":
		session(os.Args[1])
	default:
		panic("unknown operation")
	}
}
