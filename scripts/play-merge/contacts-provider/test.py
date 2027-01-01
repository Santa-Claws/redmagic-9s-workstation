#!/usr/bin/env python3
"""No checkouts changed. javac and sqlite only. All data is synthetic."""
from argparse import ArgumentParser
from base64 import b64decode
from contextlib import closing
from pathlib import Path
from runpy import run_path
import re
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
api = run_path(str(HERE / "route.py"))
ROOT = api["ROOT"]
replace = api["replace"]


def fixture(source, transformed):
    base = transformed["RedirectedContentProvider.java"]
    redirect = base[base.index("    public final Cursor query("):base.index("    @Override\n    public final String getType(")]
    scoped = transformed["ScopedContactsProvider.java"]
    entry = scoped[scoped.index("    private static void checkAccess("):]
    stock = source[ROOT + "ContactsProvider2.java"].decode()
    start = stock.index("            case DATA_ID:\n            case PROFILE_DATA_ID: {")
    case = stock[start:stock.index("            case PROFILE_PHOTO:", start)]
    check = source["ContactScope.java"].decode()
    if "TYPE_NUMBER = 2;" not in check or "DATA_ID = 3001;" not in stock:
        raise ValueError("fixture constants drifted")
    host = (HERE / "Host.java.in").read_text()
    host = replace(host, "// STOCK_CASE", case)
    host = replace(host, "// REDIRECT_QUERY", redirect)
    host = replace(host, "// SCOPED_ENTRY", entry)
    host = replace(host, "android.app.AppGlobals.", "AppGlobals.")
    host = replace(host, "android.os.RemoteException", "RemoteException")
    return host.replace("@Nullable ", "")


def schema(source):
    # Extract the relevant declarations from the frozen table creation statements.
    helper = source[ROOT + "ContactsDatabaseHelper.java"].decode()
    contract = source["frameworks/base/core/java/android/provider/ContactsContract.java"].decode()
    tables = {"contacts": "_id", "raw_contacts": "_id contact_id account_id version deleted",
              "accounts": "_id account_name account_type data_set",
              "mimetypes": "_id mimetype", "data": "_id raw_contact_id mimetype_id data_version data1"}
    lines = []
    for table, columns in tables.items():
        key = table.upper()
        if f'String {key} = "{table}";' not in helper:
            raise ValueError("table mismatch")
        start = helper.index('db.execSQL("CREATE TABLE " + Tables.' + key + ' + " ("')
        ddl = helper[start:helper.index('");");', start)]
        declarations = []
        for column in columns.split():
            name = column.upper()
            if column != "_id" and f'String {name} = "{column}";' not in contract + helper:
                raise ValueError("column mismatch: " + column)
            match = re.search(r'\.' + name + r' \+ " (INTEGER|TEXT)([^"]*)"', ddl)
            if not match:
                raise ValueError("missing declaration " + column)
            constraints = " PRIMARY KEY AUTOINCREMENT" if column == "_id" else ""
            if constraints and constraints not in match.group(2):
                raise ValueError("unexpected primary key")
            declarations.append(column + " " + match.group(1) + constraints)
        lines.append(f"CREATE TABLE {table} ({','.join(declarations)});")
    return "\n".join(lines)


DATA = """
INSERT INTO accounts VALUES(4, 'fixture', 'type', NULL), (9, 'fixture', 'type', NULL);
INSERT INTO contacts VALUES(3), (7);
INSERT INTO raw_contacts VALUES(2,3,4,6,0), (8,3,4,6,0);
INSERT INTO mimetypes VALUES(1,'vnd.android.cursor.item/phone_v2'), (2,'vnd.android.cursor.item/email_v2');
INSERT INTO data VALUES(4294967301,2,1,5,'synthetic-one'), (4294967302,8,1,5,'synthetic-two');
"""
CHANGES = {
    "local": "UPDATE accounts SET account_name=NULL,account_type=NULL",
    "unrelated": "UPDATE raw_contacts SET deleted=1 WHERE _id=8",
    "replacement": """DELETE FROM data WHERE _id=4294967301;
        INSERT INTO data VALUES(4294967301,2,1,5,'synthetic-two')""",
    "gone": "DELETE FROM data WHERE _id=4294967301",
    "changed": "UPDATE data SET data1='synthetic-two'",
    "retyped": "UPDATE data SET mimetype_id=2",
    "moved": "UPDATE data SET raw_contact_id=8",
    "merged": "UPDATE raw_contacts SET contact_id=7",
    "otherAccount": "UPDATE raw_contacts SET account_id=9",
    "renamed": "UPDATE accounts SET account_name='other'",
    "otherType": "UPDATE accounts SET account_type='other'",
    "dataset": "UPDATE accounts SET data_set='other'",
    "emptyDataset": "UPDATE accounts SET data_set=''",
    "deleted": "UPDATE raw_contacts SET deleted=1",
    "rawVersion": "UPDATE raw_contacts SET version=7",
    "dataVersion": "UPDATE data SET data_version=6",
    "missingContact": "DELETE FROM contacts",
    "missingRaw": "DELETE FROM raw_contacts",
    "missingAccount": "DELETE FROM accounts",
    "nullValue": "UPDATE data SET data1=NULL",
    "blob": "UPDATE data SET data1=CAST(data1 AS BLOB)",
}


def execute(ddl, fields):
    name, statement, *values = [b64decode(s, validate=True).decode() for s in fields]
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(ddl + DATA + CHANGES.get(name, ""))
        db.execute("PRAGMA query_only=ON")
        result = db.execute(statement, values).fetchall()
    if statement.startswith("SELECT data1 "):
        return result[0][0] if result else "-"
    if any(row != (1,) for row in result):
        raise ValueError("unexpected scoped result shape")
    return str(len(result))


def main():
    parser = ArgumentParser()
    parser.add_argument("frozen", type=Path)
    parser.add_argument("scopes", type=Path)
    args = parser.parse_args()
    source = api["inputs"](args.frozen, args.scopes)
    after = api["transform"](source)
    if set(after) != {"ScopedContactsProvider.java", "RedirectedContentProvider.java"}:
        raise ValueError("unexpected changes")
    for name in source:
        try:
            api["transform"]({**source, name: source[name] + b" "})
        except ValueError:
            continue
        raise AssertionError("drift accepted")
    ddl = schema(source)
    with TemporaryDirectory(prefix="contact-route-") as tmp:
        host = Path(tmp) / "Host.java"
        host.write_text(fixture(source, after))
        subprocess.run(["javac", "-proc:none", "--release", "17", host], check=True)
        with subprocess.Popen(["java", "-Xmx48m", "-cp", tmp, "Host"], text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
            passed = None
            try:
                for line in process.stdout:
                    if line.startswith("PASS "):
                        passed = line.strip()
                        break
                    print(execute(ddl, line.split()), file=process.stdin, flush=True)
            finally:
                process.stdin.close()
            if process.wait(timeout=10) or not passed:
                raise RuntimeError("fixture stopped")
            print(passed + f", {len(source)} input drift controls")


if __name__ == "__main__":
    main()
