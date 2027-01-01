// Host-only replay of the reviewed Blueprint source groups.
package main

import (
	"encoding/json"
	"os"
	"sort"

	"./pathtools"
)

type input struct {
	Files  []string
	Globs  map[string][]string
	Server string
	Protos []string
}

func main() {
	var in input
	if err := json.NewDecoder(os.Stdin).Decode(&in); err != nil {
		panic(err)
	}
	files := make(map[string][]byte)
	for _, f := range in.Files {
		files[f] = nil
	}
	fs := pathtools.MockFs(files)
	result := make(map[string][]string)
	eval := func(pattern string, excludes []string) {
		r, err := fs.Glob(pattern, excludes, pathtools.FollowSymlinks)
		if err != nil {
			panic(err)
		}
		result[pattern] = r.Matches
	}
	for pattern, excludes := range in.Globs {
		if pattern != in.Server {
			eval(pattern, excludes)
		}
	}
	// services.core-sources excludes the current AM/WM group by reference.
	var excludes []string
	for _, p := range in.Protos {
		excludes = append(excludes, result[p]...)
	}
	sort.Strings(excludes)
	eval(in.Server, excludes)
	if err := json.NewEncoder(os.Stdout).Encode(result); err != nil {
		panic(err)
	}
}
