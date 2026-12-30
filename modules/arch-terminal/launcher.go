// Fixed chroot entry point. No commands, paths or environment from the caller.
package main

import (
	_ "embed"
	"fmt"
	"io"
	"os"
	"os/exec"
	"runtime"
	"syscall"
	"unsafe"
)

const original = "/data/local/tiro-arch"
const uid = 65532

//go:embed verify-sample.sh
var verifyScript string

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func require(ok bool, reason string) {
	if !ok {
		panic(reason)
	}
}

func ioctl(fd uintptr, request uintptr, ptr unsafe.Pointer) {
	_, _, errno := syscall.Syscall(syscall.SYS_IOCTL, fd, request, uintptr(ptr))
	if errno != 0 {
		panic(errno)
	}
}

func run() {
	require(runtime.GOARCH == "arm64" && len(os.Args) <= 2 && os.Geteuid() == 0, "Needs the Arch terminal Magisk grant")
	runtime.LockOSThread()
	// No input is read and no guest program runs until privileges have been dropped.
	parent := original
	verify := false
	gpu := false
	wayland := false
	weston := false
	if len(os.Args) == 2 {
		switch os.Args[1] {
		case "verify":
			verify = true
		case "trial", "gpu", "wayland", "wayland-gpu", "weston":
			weston = os.Args[1] == "weston"
			wayland = weston || os.Args[1] == "wayland" || os.Args[1] == "wayland-gpu"
			gpu = os.Args[1] == "gpu" || os.Args[1] == "wayland-gpu"
			parent = original + "-trial"
		default:
			panic("Unexpected mode")
		}
	}
	dir, err := os.Lstat(parent)
	check(err)
	require(dir.IsDir() && dir.Sys().(*syscall.Stat_t).Uid == 0 && dir.Mode().Perm()&0077 == 0, "Unsafe installation directory")
	if parent != original {
		marker, err := os.ReadFile(parent + "/source.sha256")
		check(err)
		require(string(marker) == "e747dc790ff7cc43a3e6173d3d6fb6acc4557f1630a56eee8eace3fee66527a0\n", "Unexpected trial installation")
	}
	base := parent + "/rootfs"
	info, err := os.Lstat(base)
	check(err)
	require(info.IsDir() && info.Sys().(*syscall.Stat_t).Uid == 0 && info.Mode().Perm()&0022 == 0, "Unsafe guest root")
	master, err := os.OpenFile("/dev/ptmx", os.O_RDWR|syscall.O_NOCTTY, 0)
	check(err)
	defer master.Close()
	var n, unlock uint32
	ioctl(master.Fd(), syscall.TIOCSPTLCK, unsafe.Pointer(&unlock))
	ioctl(master.Fd(), syscall.TIOCGPTN, unsafe.Pointer(&n))
	slave, err := os.OpenFile(fmt.Sprintf("/dev/pts/%d", n), os.O_RDWR|syscall.O_NOCTTY, 0)
	check(err)
	defer slave.Close()
	winsize := [4]uint16{28, 44, 0, 0}
	ioctl(slave.Fd(), syscall.TIOCSWINSZ, unsafe.Pointer(&winsize))
	check(syscall.Unshare(syscall.CLONE_NEWNET))
	if wayland && !gpu {
		mountWayland(base)
	}
	if gpu {
		gpuMounts(base)
	}
	check(syscall.Chroot(base))
	check(os.Chdir("/"))
	const noNewPrivileges = 38
	_, _, errno := syscall.RawSyscall6(syscall.SYS_PRCTL, noNewPrivileges, 1, 0, 0, 0, 0)
	if errno != 0 {
		panic(errno)
	}
	check(syscall.Setgroups([]int{}))
	check(syscall.Setgid(uid))
	check(syscall.Setuid(uid))
	groups, err := syscall.Getgroups()
	check(err)
	require(os.Getuid() == uid && os.Geteuid() == uid && os.Getgid() == uid && os.Getegid() == uid && len(groups) == 0, "Wrong identity")
	syscall.Umask(0077)
	if wayland {
		runWayland(gpu, weston)
		return
	}
	if gpu {
		gpuTest()
		return
	}
	check(os.Chdir("/home/tiro"))
	cmd := exec.Command("/bin/bash", "--noprofile", "--norc", "--noediting", "-i")
	cmd.Env = []string{"PATH=/usr/bin:/bin", "LD_LIBRARY_PATH=/lib", "LANG=C.UTF-8", "HOME=/home/tiro", "USER=tiro", "LOGNAME=tiro", "TERM=dumb", "HISTFILE=", "PS1=tiro:\\w $ ", "PAGER=cat"}
	if verify {
		cmd.Args = []string{"/bin/bash", "--noprofile", "--norc", "-c", verifyScript}
		cmd.Stdin, cmd.Stdout, cmd.Stderr = os.Stdin, os.Stdout, os.Stderr
		fmt.Println("Verifier ready / UID 65532")
		check(cmd.Run())
		return
	}
	cmd.Stdin, cmd.Stdout, cmd.Stderr = slave, slave, slave
	cmd.SysProcAttr = &syscall.SysProcAttr{Setsid: true, Setctty: true, Ctty: 0, Pdeathsig: syscall.SIGHUP}
	check(cmd.Start())
	slave.Close()
	fmt.Println("Arch Linux ARM  /  UID 65532")
	go func() {
		_, _ = io.Copy(master, os.Stdin)
		_ = master.Close()
		_ = cmd.Process.Signal(syscall.SIGHUP)
	}()
	_, _ = io.Copy(os.Stdout, master)
	_ = cmd.Wait()
}

func main() {
	defer func() {
		if e := recover(); e != nil {
			fmt.Fprintln(os.Stderr, "Launch failed:", e)
			os.Exit(1)
		}
	}()
	run()
}
