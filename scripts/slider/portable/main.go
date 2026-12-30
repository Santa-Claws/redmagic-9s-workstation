// Temporary Android shell session. No root, boot hooks, ADB reverse or remote commands.
package main

import (
	"bufio"
	"context"
	"encoding/binary"
	"fmt"
	"io"
	"net"
	"os"
	"os/exec"
	"regexp"
	"strings"
	"time"
)

func shell(s string) bool {
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	return exec.CommandContext(ctx, "/system/bin/sh", "-c", s).Run() == nil
}

const awake = "dumpsys power | grep -q mWakefulness=Awake && dumpsys window policy | grep -q ' showing=false'"
const focused = "dumpsys window | grep mCurrentFocus | grep -qF app.trierarch/app.trierarch.MainActivity"
const alive = "pidof app.trierarch >/dev/null"

func desktop() bool { return shell("pidof Hyprland >/dev/null") }
func send(c net.Conn, v string) bool {
	c.SetWriteDeadline(time.Now().Add(time.Second))
	_, err := fmt.Fprintln(c, v)
	return err == nil
}

// Activity launch can return before Android assigns input focus.
func awaitFocus(check func(string) bool, pause func(time.Duration)) bool {
	for i := 0; i < 16; i++ {
		if check(focused) {
			fmt.Println("focus attempt", i+1)
			return check(awake + " && " + alive + " && " + focused)
		}
		pause(125 * time.Millisecond)
	}
	return false
}

func waitDesktop(want bool, limit time.Duration) bool {
	deadline := time.Now().Add(limit)
	for time.Now().Before(deadline) {
		if desktop() == want {
			return true
		}
		time.Sleep(100 * time.Millisecond)
	}
	return false
}
func change(c net.Conn, mode string) bool {
	began := time.Now()
	if mode == "ignore" || !shell(awake) {
		return true
	}
	if mode == "workstation" {
		if !shell("test -n \"$(getprop ro.lineage.version)\"") {
			time.Sleep(1200 * time.Millisecond)
		}
		if !shell(awake + " && " + alive) {
			fmt.Println("not ready")
			return true
		}
		if !shell("am start --activity-single-top -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n app.trierarch/.MainActivity") {
			fmt.Println("activity start failed")
			return true
		}
		if !awaitFocus(shell, time.Sleep) {
			fmt.Println("focus timeout or locked")
			return true
		}
		verb := "start"
		if desktop() {
			verb = "resume"
		}
		fmt.Println("request", verb)
		if !send(c, verb) {
			return false
		}
		if waitDesktop(true, 16*time.Second) {
			fmt.Println("desktop active ms", time.Since(began).Milliseconds())
			return true
		}
		fmt.Println("desktop timeout")
		return true
	}
	if mode != "android" {
		return false
	}
	if desktop() {
		if !send(c, "idle-exit") {
			return false
		}
		if !waitDesktop(false, 7*time.Second) {
			fmt.Println("busy, withholding Home")
			return true
		}
		if !shell(alive) || !send(c, "finish") {
			return false
		}
	}
	if shell(awake + " && " + focused + " && ! pidof Hyprland >/dev/null && input keyevent HOME") {
		fmt.Println("sent Home ms", time.Since(began).Milliseconds())
	}
	return true
}
func slider(b []byte) int {
	if len(b) != 24 {
		return -1
	}
	kind := binary.LittleEndian.Uint16(b[16:])
	code := binary.LittleEndian.Uint16(b[18:])
	v := binary.LittleEndian.Uint32(b[20:])
	if kind == 5 && code == 15 && v <= 1 {
		return int(v)
	}
	if kind == 1 && v == 1 {
		switch code {
		case 398: // KEY_RED, ON
			return 1
		case 399: // KEY_GREEN, OFF
			return 0
		}
	}
	return -1
}
func main() {
	if len(os.Args) != 4 {
		return
	}
	path := os.Args[1]
	if !regexp.MustCompile(`^/dev/input/event[0-9]+$`).MatchString(path) || !shell("test \"$(getprop ro.product.device)\" = NX769J") || desktop() {
		return
	}
	l, e := net.ListenTCP("tcp4", &net.TCPAddr{IP: net.IPv4(127, 0, 0, 1)})
	if e != nil {
		panic(e)
	}
	fmt.Println("port", l.Addr().(*net.TCPAddr).Port)
	l.SetDeadline(time.Now().Add(45 * time.Second))
	c, e := l.AcceptTCP()
	l.Close()
	if e != nil {
		return
	}
	defer c.Close()
	c.SetReadDeadline(time.Now().Add(4 * time.Second))
	r := bufio.NewReader(io.LimitReader(c, 8192))
	line, e := r.ReadString('\n')
	if e != nil || !strings.HasPrefix(line, "GET /slider HTTP/1.") {
		return
	}
	for {
		line, e = r.ReadString('\n')
		if e != nil {
			return
		}
		if line == "\r\n" {
			break
		}
	}
	c.SetReadDeadline(time.Time{})
	if !send(c, "HTTP/1.0 200 OK\r\nContent-Type: text/plain\r\n\r") {
		return
	}
	go func() { r.ReadByte(); os.Exit(0) }()
	time.AfterFunc(15*time.Minute, func() { os.Exit(0) })
	f, e := os.Open(path)
	if e != nil {
		panic(e)
	}
	defer f.Close()
	fmt.Println("armed")
	if os.Args[2] == "test" && os.Args[3] == "test" {
		if !shell(awake + " && " + focused + " && input keyevent HOME") {
			return
		}
		if change(c, "workstation") {
			time.Sleep(10 * time.Second)
			change(c, "android")
			// Keep timing output readable until the host samples it.
			time.Sleep(time.Second)
		}
		return
	}
	var b [24]byte
	for {
		if _, e = io.ReadFull(f, b[:]); e != nil {
			return
		}
		if v := slider(b[:]); v >= 0 {
			fmt.Println("switch", v)
			if !change(c, os.Args[2+v]) {
				fmt.Println("stopped")
				return
			}
		}
	}
}
