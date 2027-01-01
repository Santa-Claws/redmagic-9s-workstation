# Source after MediaProvider javac in compile.sh. Only temporary host files.
(
    set -euo pipefail
    (cd "$scopes" && sha256sum --quiet -c "$here/scopes.sha256")
    cd "$(mktemp -d "$build/storage.XXXXXX")"
    probe=$here/storage-test
    cp_host=$build/classes:$build/providers:$media/MediaProvider/android_common_apex31/combined/MediaProvider.jar:$framework
    python3 -I "$probe/probe.py" prepare "$orig" "$scopes"
    javac -proc:none -cp "$cp_host" -d host Fixture.java "$probe"/GosPackageState.java
    java -cp "host:$cp_host" com.android.providers.media.Fixture | python3 -I "$probe/probe.py" verify
)
