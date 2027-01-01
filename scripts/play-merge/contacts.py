"""Host-only source probe. Run from an empty temporary directory via contacts.sh."""
import hashlib
from pathlib import Path
import sqlite3
import sys


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"unexpected source shape for {old}")
    return source.replace(old, new)


def restrict(scoped):
    # Preserve the caller predicate verbatim instead of introducing a new OR.
    a = scoped.index("            String accountFragment =")
    b = scoped.index("            sel.append(')');", a)
    scoped = scoped[:a] + "            sel.append(origSelection);\n" + scoped[b:]

    # ContactScopesStorage only stores row IDs. A current lookup cannot prove
    # the original owner. The provider always declines unbound data grants.
    a = scoped.index("    private long[] getDataTableContactIds(")
    b = scoped.index("    private long[] queryContactIdsFromDataTable(", a)
    scoped = scoped[:a] + """
    private static long trustedOwner(ContactScopesStorage css, int type, long id) {
        return 0; // No trusted grant-time owner binding in the pinned storage.
    }

    private static boolean appendBoundData(ContactScopesStorage css, StringBuilder out,
            String dataColumn, String ownerColumn, String mimeColumn) {
        long[] numbers = css.getIds(TYPE_NUMBER);
        long[] emails = css.getIds(TYPE_EMAIL);
        boolean added = false;
        out.append("(0");
        if (numbers.length <= 100 && emails.length <= 100 - numbers.length) {
            for (int type : new int[] { TYPE_NUMBER, TYPE_EMAIL }) {
                String mime = type == TYPE_NUMBER
                        ? ContactsContract.CommonDataKinds.Phone.CONTENT_ITEM_TYPE
                        : ContactsContract.CommonDataKinds.Email.CONTENT_ITEM_TYPE;
                for (long id : type == TYPE_NUMBER ? numbers : emails) {
                    if (id <= 0) continue;
                    long owner = trustedOwner(css, type, id);
                    if (owner <= 0) continue;
                    out.append(" OR (").append(dataColumn).append('=').append(id)
                            .append(" AND ").append(ownerColumn).append('=').append(owner)
                            .append(" AND ").append(mimeColumn).append("='").append(mime)
                            .append("')");
                    added = true;
                }
            }
        }
        out.append(')');
        return added;
    }

    private long[] getDataTableContactIds(ContactScopesStorage css) {
        var sel = new StringBuilder();
        if (!appendBoundData(css, sel, BaseColumns._ID,
                ContactsContract.Data.CONTACT_ID, ContactsContract.Data.MIMETYPE)) {
            return EmptyArray.LONG;
        }
        return queryContactIdsFromDataTable(sel.toString());
    }

""" + scoped[b:]
    a = scoped.index("    private static void addDataTableIds(")
    b = scoped.index("    private void getDataOrEntityViewSelection(", a)
    scoped = scoped[:a] + scoped[b:]
    a = scoped.index("        addDataTableIds(css, ids);")
    b = scoped.index("        addAll(ids, getGroupsContactIds", a)
    return scoped[:a] + """        appendBoundData(css, b, dataColumn, contactIdColumn, mimeTypeColumn);

""" + scoped[b:]


def prepare(orig, scopes, baseline=False):
    provider = (orig / "packages/providers/ContactsProvider/src/com/android/providers/"
                "contacts/ContactsProvider2.java").read_bytes()
    if hashlib.sha256(provider).hexdigest() != "5234b6a814bcee2b9ac073d066785ad69c46e66e3cb40077bc627a6216a8c0ac":
        raise ValueError("unexpected ContactsProvider2.java revision")
    Path("ContactsProvider2.java").write_text(replace_once(
        provider.decode(), "private static Cursor createEmptyCursor(final Uri uri,",
        "static Cursor createEmptyCursor(final Uri uri,"))

    # Preserve Lineage URI/authority checks and disable dispatch in the compile probe.
    base = (scopes / "RedirectedContentProvider.java").read_text()
    base = base[:base.index("    @Override\n    public Uri validateIncomingUri(")] + "}\n"
    base = replace_once(base, "DEBUG = Log.isLoggable(TAG, Log.DEBUG);", "DEBUG = false;")
    base = replace_once(base, "return requireContext().getContentResolver().getType(uri);", "return null;")
    base = replace_once(base, "return queryInner(uri, projection, selection, selectionArgs, sortOrder);",
                        'throw new UnsupportedOperationException("compile only");')
    Path("RedirectedContentProvider.java").write_text(base)

    scoped = (scopes / "ScopedContactsProvider.java").read_text()
    # UI helper is outside the pinned subset. Inherit the empty call implementation.
    scoped = scoped[:scoped.index("    private void checkContactScopesUiCaller()")] + "}\n"
    # GroupMembership.MIMETYPE is the column name. Require the group MIME value.
    scoped = replace_once(scoped, " + '=' + ContactsContract.CommonDataKinds.GroupMembership.MIMETYPE);",
                          """ + "='" + ContactsContract.CommonDataKinds.GroupMembership.CONTENT_ITEM_TYPE + "'");""")
    if not baseline:
        scoped = restrict(scoped)
    Path("ScopedContactsProvider.java").write_text(scoped)

    methods = (scoped[scoped.index("    private static final int CHARS_PER_ID"):
                      scoped.index("    private long[] queryContactIdsFromDataTable(")]
               + scoped[scoped.index("    private LongArray getContactIds("):scoped.index("    static Uri getUri(")]
               + scoped[scoped.index("    private static void appendSelectionList(LongArray"):scoped.rindex("}")])
    if not baseline:
        # Only the SQL fixtures have trusted, synthetic grant snapshots.
        methods = replace_once(methods,
            "return 0; // No trusted grant-time owner binding in the pinned storage.",
            "return fixtureOwner(type, id);")
    template = Path(__file__).with_name("contacts-fixture.java.in").read_text()
    Path("Filters.java").write_text(replace_once(template, "    // INSERT SELECTION BUILDERS", methods))


def check():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE contacts(_id INTEGER);
        INSERT INTO contacts VALUES (1), (2);
        CREATE TABLE raw(contact_id INTEGER);
        INSERT INTO raw VALUES (1), (2);
        CREATE TABLE data(_id INTEGER, contact_id INTEGER, mimetype TEXT, data1 TEXT);
        CREATE VIEW entities AS SELECT _id AS data_id, contact_id, mimetype FROM data;
    """)
    for owner in (1, 2):
        for i, mime in enumerate(("phone_v2", "email_v2", "name", "photo", "group_membership"), 1):
            # Group 7 belongs to contact 1. An unrelated phone row also has value 7.
            value = {(1, 5): "7", (2, 5): "8", (2, 1): "7"}.get((owner, i))
            db.execute("INSERT INTO data VALUES (?,?,?,?)",
                       (10 * owner + i, owner, "vnd.android.cursor.item/" + mime, value))

    expected = []
    whole = [11, 12, 13]
    for data in ([], whole, whole, [11, 13], [12, 13], whole):
        owner = [1] if data else []
        expected.extend([("contacts", owner), ("raw", owner), ("data", data), ("entities", data)])
    index = lookups = 0
    for line in sys.stdin:
        view, sql = line.strip().split(" ", 1)
        if view == "lookup":
            lookups += 1
            view, column, ids = "data", "contact_id", [1]
        else:
            name, ids = expected[index]
            if name != view:
                raise ValueError(f"unexpected view {view}")
            column = {"raw": "contact_id", "entities": "data_id"}.get(view, "_id")
            index += 1
        rows = db.execute(f"SELECT DISTINCT {column} FROM {view} WHERE {sql} ORDER BY 1")
        if [row[0] for row in rows] != ids:
            raise ValueError(f"unexpected {view} results for {sql}")
    if index != len(expected) or lookups != 20:
        raise ValueError("incomplete contact filter fixture")
    print(f"Adapted ContactsProvider compile passed, {index} synthetic selections and {lookups} lookups passed")


if __name__ == "__main__":
    if sys.argv[1:] == ["check"]:
        check()
    elif len(sys.argv) == 4 and sys.argv[1] in ("prepare", "baseline"):
        prepare(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[1] == "baseline")
    else:
        raise SystemExit("use contacts.sh")
