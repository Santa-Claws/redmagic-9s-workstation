#!/usr/bin/env bash
# Host extraction test and isolated target build. No device operations.
set -euo pipefail
umask 077
[[ $# == 2 && $EUID != 0 ]] || { echo 'Usage: check-candidate.sh ARCHIVE NEW_OUTPUT_DIR' >&2; exit 2; }
src=$(cd "$(dirname "$0")/../arch-base" && pwd)
archive=$(realpath "$1")
hash=$(sha256sum "$archive" | cut -d' ' -f1)
[[ $(basename "$archive") == "candidate-$hash.tar.gz" ]]
bytes=$(stat -c %s "$archive")
mkdir -m 700 "$2"
cd "$2"
cp "$src"/{main,extract,extract_test}.go .
sed -i "s/^const digest = .*/const digest = \"$hash\"/;s/829367416/$((bytes+1))/;s/829367415/$bytes/" extract.go
sed -i 's|^const base = .*|const base = "/data/local/tiro-arch-trial"|' main.go
grep -qx 'const base = "/data/local/tiro-arch-trial"' main.go
export GOPROXY=off CGO_ENABLED=0
TIRO_ARCHIVE="$archive" go test -v main.go extract.go extract_test.go
GOARCH=arm64 GOOS=linux go vet main.go extract.go
GOARCH=arm64 GOOS=linux go build -trimpath -ldflags="-s -w" -o trial-helper main.go extract.go
sha256sum trial-helper
