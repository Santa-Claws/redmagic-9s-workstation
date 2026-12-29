package main

import (
	"archive/tar"
	"compress/gzip"
	"crypto/sha256"
	"fmt"
	"io"
	"os"
	"path"
	"strings"
)

const digest = "42a4eeaa038994ffd31fa173256ef2f0ef511358eeb41b9ea1f8626391b9b319"
const guestID = 65532

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func need(ok bool, reason string) {
	if !ok {
		panic(reason)
	}
}

// Only parse a private copy after checking the pinned archive.
func verifiedCopy(r io.Reader, dir string) *os.File {
	f, err := os.CreateTemp(dir, ".archive-")
	check(err)
	check(os.Remove(f.Name()))
	hash := sha256.New()
	n, err := io.Copy(io.MultiWriter(f, hash), io.LimitReader(r, 829367416))
	check(err)
	need(n == 829367415 && fmt.Sprintf("%x", hash.Sum(nil)) == digest, "archive size or SHA-256 mismatch")
	_, err = f.Seek(0, 0)
	check(err)
	return f
}

func local(s string) string {
	s = strings.TrimSuffix(strings.TrimPrefix(s, "./"), "/")
	need(s != "" && s != "." && s != ".." && !strings.HasPrefix(s, "/") && !strings.HasPrefix(s, "../") && path.Clean(s) == s, "unexpected archive path")
	return s
}

func extract(root *os.Root, source io.Reader) {
	gz, err := gzip.NewReader(source)
	check(err)
	defer gz.Close()
	tr := tar.NewReader(gz)
	type link struct{ name, target string }
	var links []link
	count := 0
	for {
		h, err := tr.Next()
		if err == io.EOF {
			break
		}
		check(err)
		name := local(h.Name)
		mode := h.FileInfo().Mode().Perm() & 0755
		switch h.Typeflag {
		case tar.TypeDir:
			check(root.Mkdir(name, mode|0700))
		case tar.TypeReg:
			f, err := root.OpenFile(name, os.O_WRONLY|os.O_CREATE|os.O_EXCL, mode)
			check(err)
			_, err = io.Copy(f, tr)
			check(f.Close())
			check(err)
		case tar.TypeLink:
			target := local(h.Linkname)
			info, err := root.Lstat(target)
			check(err)
			need(info.Mode().IsRegular(), "non-regular hardlink")
			check(root.Link(target, name))
		case tar.TypeSymlink:
			// Absolute targets are guest paths. Create these only after all data files.
			links = append(links, link{name, h.Linkname})
		default:
			panic("unexpected special file")
		}
		count++
	}
	for _, l := range links {
		check(root.Symlink(l.target, l.name))
	}
	fmt.Println("Extracted entries:", count)
}

func configure(root *os.Root, assignOwner bool) {
	for _, name := range []string{"passwd", "group", "shadow", "gshadow"} {
		file := "etc/" + name
		data, err := root.ReadFile(file)
		check(err)
		lines := strings.Split(strings.TrimSuffix(string(data), "\n"), "\n")
		for i, line := range lines {
			parts := strings.Split(line, ":")
			need(len(parts) >= 3 && parts[0] != "tiro", "invalid or duplicate account")
			if strings.HasSuffix(name, "shadow") {
				parts[1] = "!"
				lines[i] = strings.Join(parts, ":")
			} else {
				need(parts[2] != fmt.Sprint(guestID), "guest ID in use")
			}
		}
		add := map[string]string{
			"passwd":  "tiro:x:65532:65532:Workstation:/home/tiro:/bin/bash",
			"group":   "tiro:x:65532:",
			"shadow":  "tiro:!:::::::",
			"gshadow": "tiro:!::",
		}
		check(root.WriteFile(file, []byte(strings.Join(append(lines, add[name]), "\n")+"\n"), 0600))
		if strings.HasSuffix(name, "shadow") {
			check(root.Chmod(file, 0600))
		}
	}
	check(root.Mkdir("home/tiro", 0700))
	if assignOwner {
		check(root.Chown("home/tiro", guestID, guestID))
	}
	check(root.Chmod("tmp", os.ModeSticky|0777))
}
