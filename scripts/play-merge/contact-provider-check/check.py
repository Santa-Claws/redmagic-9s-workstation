"""Offline projection boundary check with synthetic input only."""
from hashlib import sha256
from pathlib import Path
import os
import re
import sqlite3
import subprocess
import sys
import tempfile


def pinned(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected revision of {path.name}")
    return data.decode() if path.suffix == ".java" else path


def section(src, start, end):
    i = src.index(start)
    return src[i:src.index(end, i)]


def source(frozen, scopes):
    p = frozen / "packages/providers/ContactsProvider/src/com/android/providers/contacts"
    cp = pinned(p / "ContactsProvider2.java",
                "5234b6a814bcee2b9ac073d066785ad69c46e66e3cb40077bc627a6216a8c0ac")
    db = pinned(p / "ContactsDatabaseHelper.java",
                "c26f29c4f3e316db38b59a650c197d2905c78580d2a9f5c50d6201834408c94f")
    agg = pinned(p / "aggregation/AbstractContactAggregator.java",
                 "004e8da52a2f90576cbd5038600570150d493599e7ea0525477cfaa0cee771d2")
    scoped = pinned(scopes / "ScopedContactsProvider.java",
                    "89d041dd59f3115a5735822d6886457320975c57af596a23dfb8767b0a6d1cd2")
    if "return provider().query(uri, projection, sel.toString(), selectionArgs, sortOrder);" not in scoped:
        raise ValueError("Recheck projection forwarding")
    # Include only tested, direct columns and the corresponding submaps.
    fields = {"Data.DATA1", "Data.SYNC1", "Data.SYNC2", "Data.SYNC3", "Data.SYNC4",
              "Contacts.LOOKUP_KEY", "Contacts.PHOTO_URI", "RawContacts.SOURCE_ID",
              "RawContacts.BACKUP_ID", "RawContacts.ACCOUNT_NAME", "RawContacts.DATA_SET"}
    maps = []
    for name in ("sDataColumns", "sContactsColumns", "sRawContactColumns",
                 "sRawContactColumnsRestricted", "sDataProjectionMap",
                 "sDataProjectionMapRestricted", "sDistinctDataProjectionMap"):
        body = section(cp, "private static final ProjectionMap " + name + " =", ".build();")
        calls = re.findall(r"\.(add(?:All)?)\(([\w.]+)\)", body)
        terms = "".join(f".{op}({arg})" for op, arg in calls if arg in fields)
        maps.append(f"static final ProjectionMap {name} = ProjectionMap.builder(){terms}.build();")
        fields.add(name)
    code = Path(__file__).with_name("Fixture.java.in").read_text()
    fragments = {
        "PROJECTION_MAPS": "\n".join(maps),
        "LOOKUP_COLUMNS": section(agg, "private interface LookupKeyQuery", "public final void updateLookupKeyForRawContact"),
        "LOOKUP": section(agg, "protected String computeLookupKeyForContact", "\n    /**"),
        "IN_PROJECTION": section(db, "public static boolean isInProjection(", "\n    /**\n     * Returns a detailed"),
        "DISTINCT": section(cp, "private static final String[] DISTINCT_DATA_PROHIBITING_COLUMNS", "\n\n"),
        "DISTINCT_TEST": section(cp, "boolean useDistinct = distinct || !ContactsDatabaseHelper", "qb.setDistinct"),
        "CHOOSE_MAP": section(cp, "final ProjectionMap dataProjectionMap = isDataProjectionRestricted()", "\n        }"),
        "COPY": section(scoped, "private MatrixCursor cursorToMatrixCursor", "Uri notificationUri =")
    }
    for key, value in fragments.items():
        code = code.replace("/*" + key + "*/", value)
    return code


def fixtures():
    # Data is the selected row. The merged sibling only contributes to the aggregate lookup.
    db = sqlite3.connect(":memory:")
    db.executescript("""
      CREATE TABLE raw (_id INTEGER PRIMARY KEY, display_name, account_type_and_data_set,
                        account_name, sourceid, contact_id, data_set, backup_id);
      INSERT INTO raw VALUES (7,'A','typeA/setA','ownerA','SOURCEA',10,'setA','backupA'),
                             (8,'B','typeB','ownerB','SOURCEB',20,NULL,NULL),
                             (9,'C','typeC','ownerC','SOURCEC',30,NULL,NULL);
      CREATE TABLE data (_id INTEGER PRIMARY KEY, raw_contact_id, data1, photo_uri,
                         data_sync1, data_sync2, data_sync3, data_sync4);
      INSERT INTO data VALUES (1,7,'selected','photo','opaque1','opaque2','opaque3','opaque4'),
                              (2,8,'other',NULL,NULL,NULL,NULL,NULL);
    """)
    try:
        for merged in (False, True, False):
            db.execute("UPDATE raw SET contact_id=? WHERE _id=8", (10 if merged else 20,))
            rows = db.execute("SELECT _id,display_name,account_type_and_data_set,account_name,"
                              "sourceid FROM raw WHERE contact_id=? ORDER BY _id", (10,)).fetchall()
            selected, = db.execute("SELECT data1,photo_uri,data_sync1,data_sync2,data_sync3,data_sync4,"
                                   "sourceid,data_set,backup_id,account_name FROM data JOIN raw "
                                   "ON data.raw_contact_id=raw._id WHERE data._id=?", (1,)).fetchall()
            yield str(len(rows)) + "\n" + "".join("\t".join(map(str, row)) + "\n" for row in rows) + "\t".join(selected) + "\n"
    finally:
        db.close()


def run(frozen, scopes, tmp):
    sdk = pinned(frozen / "prebuilts/sdk/36/public/android.jar",
                 "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    (tmp / "Fixture.java").write_text(source(frozen, scopes))
    for name, digest in (
        ("packages/providers/ContactsProvider/src/com/android/providers/contacts/ContactLookupKey.java",
         "f29ebc411bebcdffd287de0917a92dd5551e77f507c06b616f3cdf21c1dd8ba9"),
        ("frameworks/ex/common/java/com/android/common/content/ProjectionMap.java",
         "3902c71da07e983f3f9cadfdcecd1425aee633ff83ab64c0d3657b73bf88e966")):
        (tmp / Path(name).name).write_text(pinned(frozen / name, digest))
    bin_dir = frozen / "prebuilts/jdk/jdk21/linux-x86/bin"
    opts = ["-Xmx80m", "-XX:ActiveProcessorCount=1", "-XX:-UsePerfData", "-Djava.io.tmpdir=" + str(tmp)]
    env = {"PATH": "/usr/bin:/bin", "TMPDIR": str(tmp), "LANG": "C"}
    subprocess.run([bin_dir / "javac", *["-J" + opt for opt in opts], "-proc:none", "--release", "17",
                    "-cp", sdk, "-d", tmp, *sorted(tmp.glob("*.java"))], check=True, cwd=tmp, env=env)
    subprocess.run([bin_dir / "java", *opts, "-ea", "-cp", tmp, "com.android.providers.contacts.Fixture"],
                   check=True, cwd=tmp, env=env, input="".join(fixtures()), text=True)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("check.py FROZEN SCOPES PRIVATE_SCRATCH")
    f, s, scratch = (Path(x).resolve(strict=True) for x in sys.argv[1:])
    if scratch.stat().st_uid != os.getuid() or scratch.stat().st_mode & 0o077:
        raise ValueError("Use private scratch")
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        run(f, s, Path(temp))
