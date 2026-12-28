package main

import "testing"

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
