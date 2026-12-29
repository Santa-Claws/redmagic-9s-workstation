package main

import (
	"os"
	"testing"
)

func TestPaths(t *testing.T) {
	for _, s := range []string{"../escape", "./../escape", "/absolute", "dir/../a", ".", ""} {
		func() {
			defer func() {
				if recover() == nil {
					t.Error("accepted", s)
				}
			}()
			local(s)
		}()
	}
	if local("./usr/bin/bash") != "usr/bin/bash" {
		t.Fatal("bad relative path")
	}
}

func TestArchive(t *testing.T) {
	archive := os.Getenv("TIRO_ARCHIVE")
	if archive == "" {
		t.Skip("set TIRO_ARCHIVE to run full extraction test")
	}
	src, err := os.Open(archive)
	check(err)
	defer src.Close()
	dir := t.TempDir()
	f := verifiedCopy(src, dir)
	defer f.Close()
	root, err := os.OpenRoot(dir)
	check(err)
	defer root.Close()
	extract(root, f)
	configure(root, false)
	for _, name := range []string{"bin/bash", "usr/bin/pacman", "lib/ld-linux-aarch64.so.1", "home/tiro"} {
		_, err = root.Stat(name)
		check(err)
	}
}
