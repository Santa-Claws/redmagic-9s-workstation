package main

import (
	"testing"
	"time"
)

func TestSlider(t *testing.T) {
	b := make([]byte, 24)
	for _, v := range []struct {
		kind  byte
		code  uint16
		value byte
		want  int
	}{
		{1, 398, 1, 1}, {1, 399, 1, 0}, {1, 398, 0, -1}, {1, 399, 2, -1}, {1, 142, 1, -1},
		{5, 15, 1, 1}, {5, 15, 0, 0}, {5, 15, 2, -1}, {1, 15, 1, -1}, {5, 14, 1, -1}, {0, 0, 0, -1},
	} {
		b[16], b[18], b[19], b[20] = v.kind, byte(v.code), byte(v.code>>8), v.value
		if got := slider(b); got != v.want {
			t.Errorf("%v got %d", v, got)
		}
	}
	if slider(b[:23]) != -1 {
		t.Error("short event")
	}
}

func TestAwaitFocus(t *testing.T) {
	for _, tc := range []struct {
		name           string
		readyAfter     int
		unlocked, want bool
		pauses         int
	}{
		{"immediate", 0, true, true, 0},
		{"late", 4, true, true, 4},
		{"lost focus or locked", 1, false, false, 1},
		{"timeout", 20, true, false, 16},
	} {
		t.Run(tc.name, func(t *testing.T) {
			count := 0
			check := func(command string) bool {
				switch command {
				case focused:
					return count >= tc.readyAfter
				case awake + " && " + alive + " && " + focused:
					return tc.unlocked
				default:
					t.Fatalf("unexpected command %q", command)
					return false
				}
			}
			if got := awaitFocus(check, func(time.Duration) { count++ }); got != tc.want || count != tc.pauses {
				t.Fatalf("got %v after %d pauses", got, count)
			}
		})
	}
}
