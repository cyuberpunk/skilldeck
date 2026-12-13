package main

import "testing"

func TestParseSize(t *testing.T) {
	cases := []struct {
		in     string
		w, h   int
		wantOK bool
	}{
		{"120x30", 120, 30, true},
		{"126x40", 126, 40, true},
		{"120 x 30", 120, 30, true},
		{" 120 x 30 ", 120, 30, true},
		{"80X24", 80, 24, true},
		{"1x1", 1, 1, true},
		{"120", 0, 0, false},
		{"120x", 0, 0, false},
		{"x30", 0, 0, false},
		{"120x0", 0, 0, false},
		{"120x-1", 0, 0, false},
		{"abcx30", 0, 0, false},
		{"", 0, 0, false},
	}
	for _, c := range cases {
		w, h, ok := parseSize(c.in)
		if ok != c.wantOK || w != c.w || h != c.h {
			t.Errorf("parseSize(%q) = %d, %d, %v; want %d, %d, %v", c.in, w, h, ok, c.w, c.h, c.wantOK)
		}
	}
}
