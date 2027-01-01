"""Synthetic state changes for the disabled provider's host-only SQL builders."""
from pathlib import Path
import sqlite3
import subprocess
import sys


def prepare(unbound=False):
    path = Path("Filters.java")
    fixture = path.read_text()
    source = Path("ScopedContactsProvider.java").read_text()
    start = source.index("        if (origSelection != null) {")
    end = source.index("        if (DEBUG)", start)
    # Keep the actual predicate composition block, including account normalization.
    compose = source[start:end]
    driver = """
    private static final java.util.Scanner replies = new java.util.Scanner(System.in);
    private static long[] ids(String s) {
        if (s.isEmpty()) return new long[0];
        return Arrays.stream(s.split(",")).mapToLong(Long::parseLong).toArray();
    }
    private long[] queryContactIdsFromDataTable(String selection) {
        System.out.println("lookup " + selection);
        return ids(replies.nextLine());
    }
    private static String compose(StringBuilder sql, String origSelection) {
        var sel = new StringBuilder("(").append(sql).append(')');
    """ + compose + """
        return sel.toString();
    }
    public static void main(String[] args) {
        var f = new Filters();
        var css = new ContactScopesStorage(ids(args[0]), ids(args[1]), ids(args[2]), ids(args[3]));
    """
    prefix = fixture[:fixture.index("    // All selected rows")]
    methods = fixture[fixture.index("    private static final int CHARS_PER_ID"):
                      fixture.index("    public static void main")]
    if unbound:
        # Restore the complete selection method block from the scratch
        # provider so this lane has no fixtureOwner call.
        start = "    private static long trustedOwner("
        end = "    private static boolean appendBoundData("
        methods = (methods[:methods.index(start)] + source[source.index(start):source.index(end)]
                   + methods[methods.index(end):])
        if "fixtureOwner(" in methods:
            raise ValueError("unexpected binding in unbound provider")
    loop = fixture[fixture.index("            for (String view"):fixture.index("                System.out.println(view")]
    path.write_text(prefix + methods + driver + loop + """
            String predicate = null;
            if (args.length == 5) {
                if (args[4].equals("account")) {
                    if (view.equals("raw")) {
                        predicate = "contact_id = 1 AND account_name IS NULL";
                    }
                } else {
                    predicate = args[4].replace("OWNER", view.equals("contacts") ? "_id" : "contact_id");
                }
            }
            System.out.println(view + " " + compose(sql, predicate));
        }
    }
}
""")


def fixture():
    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE contacts(_id INTEGER PRIMARY KEY, account_name TEXT);
        INSERT INTO contacts VALUES (1,NULL),(2,'A'),(3,'B');
        CREATE VIEW raw AS SELECT _id AS contact_id, account_name FROM contacts;
        CREATE TABLE data(_id INTEGER PRIMARY KEY, contact_id INTEGER, mimetype TEXT, data1 TEXT);
        CREATE VIEW entities AS SELECT _id AS data_id, contact_id, mimetype FROM data;
    """)
    for owner in (1, 2, 3):
        for i, mime in enumerate(("phone_v2", "email_v2", "name", "photo", "group_membership"), 1):
            key = 10 * owner + i
            # 31 is a phone, never a group membership, even though its value is 7.
            value = {15: "7", 25: "7", 35: "8", 31: "7"}.get(key)
            db.execute("INSERT INTO data VALUES (?,?,?,?)",
                       (key, owner, "vnd.android.cursor.item/" + mime, value))
    return db


def query(db, grants, predicate=None, params=()):
    args = ["java", "-cp", "host", "Filters", *grants]
    if predicate:
        args.append(predicate)
    result = {}
    columns = dict(contacts="_id", raw="contact_id", data="_id", entities="data_id")
    with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as proc:
        try:
            for line in proc.stdout:
                view, sql = line.rstrip().split(" ", 1)
                if view == "lookup":
                    rows = db.execute(f"SELECT contact_id FROM data WHERE {sql} ORDER BY _id")
                    print(",".join(str(row[0]) for row in rows), file=proc.stdin, flush=True)
                    continue
                column = columns.pop(view)
                rows = db.execute(f"SELECT {column} FROM {view} WHERE {sql} ORDER BY 1", params)
                result[view] = [row[0] for row in rows]
        finally:
            proc.stdin.close()
    if proc.returncode or columns:
        raise RuntimeError("incomplete Java fixture")
    return result


def check(baseline, unbound):
    db = fixture()
    count = 0

    def expect(label, grants, owners, rows, predicate=None, params=(), raw=None):
        nonlocal count
        result = query(db, grants, predicate, params)
        if result != dict(contacts=owners, raw=owners if raw is None else raw, data=rows, entities=rows):
            raise ValueError(f"{label} changed, review policy and baseline {result}")
        count += 1

    group = ("7", "", "", "")
    phone = ("", "", "11", "")
    empty = ("", "", "", "")
    expect("two members", group, [1, 2], [11, 12, 13, 21, 22, 23])
    # Raw-only query should retain the explicit owner restriction even if the
    # account check is normalized. The baseline includes both group members.
    expect("account rewrite widens raw predicate within allowed group", group, [1, 2],
           [11, 12, 13, 21, 22, 23], "account", raw=[1, 2] if baseline else [1])
    if unbound:
        expect("unbound number", phone, [], [])
        expect("unbound email", ("", "", "", "22"), [], [])
        expect("group still valid", ("7", "", "", "32"), [1, 2], [11, 12, 13, 21, 22, 23])
        expect("whole still valid", ("", "1", "21", ""), [1], [11, 12, 13])
        print(f"Provider without owner bindings - {count} snapshots across four views.")
        return
    expect("overlap", ("7,7", "1", "11", "32"), [1, 2, 3], [11, 12, 13, 21, 22, 23, 32, 33])
    expect("two selected owners", ("", "", "11", "22"), [1, 2], [11, 13, 22, 23])
    expect("restricted predicate", group, [2], [21, 22, 23],
           "OWNER = ? OR OWNER = ?", (2, 3))
    db.execute("UPDATE data SET data1 = CASE _id WHEN 25 THEN '8' ELSE '7' END WHERE _id IN (25,35)")
    expect("members changed", group, [1, 3], [11, 12, 13, 31, 32, 33])
    expect("empty grants", empty, [], [])
    db.execute("DELETE FROM data WHERE _id IN (15,35)")
    expect("group emptied", group, [], [])
    expect("selected number", phone, [1], [11, 13])
    if not baseline:
        expect("missing binding", ("", "", "21", ""), [], [])
        expect("wrong grant type", ("", "", "", "11"), [], [])
        expect("mixed bound and unbound", ("", "", "11,21", ""), [1], [11, 13])
        expect("too many data grants", ("", "", ",".join(["11"] * 101), ""), [], [])
        expect("whole with unbound number", ("", "3", "21", ""), [3], [31, 32, 33])
        db.execute("UPDATE data SET mimetype='vnd.android.cursor.item/phone_v2' WHERE _id=22")
        expect("selected email changed to number", ("", "", "", "22"), [], [])
    db.execute("DELETE FROM data WHERE _id=11")
    expect("deleted number", phone, [], [])
    db.execute("INSERT INTO data VALUES (11,3,'vnd.android.cursor.item/phone_v2',NULL)")
    expect("replacement owner", phone, [3] if baseline else [], [11, 33] if baseline else [])
    db.execute("UPDATE data SET mimetype='vnd.android.cursor.item/photo' WHERE _id=11")
    expect("replacement photo", phone, [3] if baseline else [], [11, 33] if baseline else [])
    db.execute("UPDATE data SET contact_id=1 WHERE _id=11")
    expect("same owner but photo", phone, [1] if baseline else [], [11, 13] if baseline else [])
    expect("empty after reuse", empty, [], [])
    label = "Baseline including three known gaps" if baseline else "Restricted synthetic grants"
    print(f"{label} - {count} snapshots across four views. Dispatch remains disabled.")


if __name__ == "__main__":
    if sys.argv[1:] in (["prepare"], ["unbound"]):
        prepare(sys.argv[1] == "unbound")
    elif sys.argv[1:] in (["baseline-check"], ["prepare-check"], ["unbound-check"]):
        check(sys.argv[1] == "baseline-check", sys.argv[1] == "unbound-check")
    else:
        raise SystemExit("use run.sh")
