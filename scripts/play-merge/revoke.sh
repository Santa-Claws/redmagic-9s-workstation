# Source after storage-test.sh in compile.sh. Adapted copies only.
(
    set -euo pipefail
    (cd "$scopes" && sha256sum --quiet -c "$here/scopes.sha256")
    cd "$(mktemp -d "$build/revoke.XXXXXX")"
    probe=$here/revoke
    python3 -I "$probe/adapt.py" "$scopes"
    cp_media=$build/classes:$media/apex/framework/framework-mediaprovider.impl/android_common_apex31/combined/framework-mediaprovider.jar:$media/MediaProvider/android_common_apex31/combined/MediaProvider.jar:$framework
    javac -J-Xmx768m "${opts[@]}" --patch-module java.base="$build/base" \
        -cp "$cp_media" -d adapted LocalCallingIdentity.java StorageScopesHooks.java StorageScopesAppHooks.java
    javac -proc:none -cp "adapted:$cp_media" -d host Revoke.java "$probe/GosPackageState.java"
    java -cp "host:adapted:$cp_media" com.android.providers.media.Revoke
)
