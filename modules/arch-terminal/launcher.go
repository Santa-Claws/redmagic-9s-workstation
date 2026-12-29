// Fixed chroot entry point. No commands, paths or environment from the caller.
package main

import (
	"fmt"
	"io"
	"net/netip"
	"os"
	"os/exec"
	"runtime"
	"syscall"
	"unsafe"
)

const base = "/data/local/tiro-arch/rootfs"
const uid = 65532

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
	var mirror string
	if len(os.Args) == 1 {
		check(syscall.Unshare(syscall.CLONE_NEWNET))
	} else {
		ip, err := netip.ParseAddr(os.Args[1])
		check(err)
		require(ip.Is4() && ip.IsGlobalUnicast() && !ip.IsPrivate(), "Unexpected mirror address")
		mirror = ip.String()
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
	check(os.Chdir("/home/tiro"))
	cmd := exec.Command("/bin/bash", "--noprofile", "--norc", "--noediting", "-i")
	cmd.Env = []string{"PATH=/usr/bin:/bin", "LD_LIBRARY_PATH=/lib", "LANG=C.UTF-8", "HOME=/home/tiro", "USER=tiro", "LOGNAME=tiro", "TERM=dumb", "HISTFILE=", "PS1=tiro:\\w $ ", "PAGER=cat"}
	if mirror != "" {
		// The guest has no resolver daemon. Supply a session-only curl binding.
		cmd.Env = append(cmd.Env, "TIRO_MIRROR_IP="+mirror,
			"TIRO_CORE=https://mirror.math.princeton.edu/pub/archlinuxarm/aarch64/core",
			`BASH_FUNC_tiro-curl%%=() { command curl -q --proto '=https' --resolve "mirror.math.princeton.edu:443:$TIRO_MIRROR_IP" --connect-timeout 10 --max-time 60 --fail --silent --show-error "$@"; }`)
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
