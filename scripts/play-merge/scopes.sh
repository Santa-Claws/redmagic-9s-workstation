#!/usr/bin/env bash
# Source-only inputs from GrapheneOS tag 2026061602.
set -euo pipefail
umask 077
[[ $# == 1 ]] || { echo "Usage: $0 NEW_DIRECTORY" >&2; exit 2; }
here=$(dirname "$(realpath "$0")")
mkdir -- "$1"
cd "$1"
root=https://raw.githubusercontent.com/GrapheneOS/platform
fw=frameworks_base/7d409cf5c025de0731d60aaf20aba19db1da155f/core/java
for file in "$fw"/android/ext/cscopes/{ContactScope,ContactScopesApi,ContactScopesStorage} \
            "$fw"/com/android/internal/app/{ContactScopes,ContentProviderRedirector,RedirectedContentProvider,StorageScopesAppHooks} \
            "$fw"/android/app/StorageScope \
            packages_providers_ContactsProvider/7f1cf78020da7267556e1cad40a82bcf67674866/src/com/android/providers/contacts/ScopedContactsProvider \
            packages_providers_MediaProvider/967d76aecbb7ad1384ff4c0d6bcb0fa4b00c511f/src/com/android/providers/media/{StorageScopesHooks,LocalCallingIdentity}; do
    curl --fail --silent --show-error --retry 2 --max-time 30 -O "${root}_$file.java"
done
curl --fail --silent --show-error --retry 2 --max-time 30 -O "${root}_packages_apps_AppCompatConfig/4bcc537aea249d2caf16c5f0425437dde175f979/generator/proto/app_compat_config.proto"
sha256sum -c "$here/scopes.sha256"
