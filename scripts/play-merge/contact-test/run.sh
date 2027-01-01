#!/usr/bin/env bash
set -euo pipefail
umask 077
[[ $# == 4 ]] || { echo "usage: bash run.sh FROZEN SCOPES CLASSES FRAMEWORK_CP" >&2; exit 2; }
here=$(dirname "$(realpath "$0")")
orig=$(realpath -e "$1")
scopes=$(realpath -e "$2")
classes=$(realpath -e "$3")
framework=$4
(cd "$scopes" && sha256sum --quiet -c "$here/../scopes.sha256")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
(
    cd "$work"
    for mode in baseline prepare; do
        python3 -I "$here/../contacts.py" "$mode" "$orig" "$scopes"
        python3 -I "$here/check.py" prepare
        javac -proc:none -cp "$classes:$framework" -d host Filters.java
        python3 -I "$here/check.py" "$mode"-check
    done
    python3 -I "$here/../contacts.py" prepare "$orig" "$scopes"
    python3 -I "$here/check.py" unbound
    javac -proc:none -cp "$classes:$framework" -d host Filters.java
    python3 -I "$here/check.py" unbound-check
)
