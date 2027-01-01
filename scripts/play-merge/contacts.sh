# Source after compile.sh has built the framework and ContactScope classes.
(
    set -euo pipefail
    (cd "$scopes" && sha256sum --quiet -c "$here/scopes.sha256")
    contacts=$base/packages/providers/ContactsProvider/ContactsProvider/android_common/combined/ContactsProvider.jar
    test -s "$contacts"
    cd "$(mktemp -d "$build/contacts.XXXXXX")"
    python3 -I "$here/contacts.py" prepare "$orig" "$scopes"
    javac -J-Xmx768m "${opts[@]}" --patch-module java.base="$build/base" \
        -cp "$build/classes:$contacts:$framework" -d compiled \
        ContactsProvider2.java RedirectedContentProvider.java ScopedContactsProvider.java
    test -s compiled/com/android/providers/contacts/ScopedContactsProvider.class
    javac -proc:none -cp "$build/classes:$framework" -d host Filters.java
    java -cp host Filters | python3 -I "$here/contacts.py" check
)
