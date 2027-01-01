"""Exercise Android 16 selected-media revocation against synthetic Owner rows."""
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "android-lab"))
import host
from artifacts import require


def read(file, digest):
    data = file.read_bytes()
    require(hashlib.sha256(data).hexdigest() == digest, f"{file.name} drift")
    return data.decode()


def method(src, sig):
    require(src.count(sig) == 1, sig)
    start = src.index(sig)
    return src[start:src.index("\n    }", start) + 6]


def populate(frozen, target):
    root = frozen / "packages/providers/MediaProvider"
    src = root / "src/com/android/providers/media"
    provider = read(src / "MediaProvider.java",
                    "a3e8736f0e12a66b7e7f557872f78f16ed5141bffb8b4e79e9367ace26c260ca")
    owner = read(src / "FilesOwnershipUtils.java",
                 "158cce42cc0b39c3d9302f32e0a5e3d6cd691384cd982c52a7d8d7a5697c75e2")
    store = read(root / "apex/framework/java/android/provider/MediaStore.java",
                 "ecc32affcf8e651ee4d9582264985b1fdc65450fd21edff35ca4c9dffe6efc4e")
    picker = root / "photopicker/src/com/android/photopicker"
    read(picker / "MainActivity.kt", "cff427638a80b1197571d086cc25501a3ba7b6f13952ddba562fa063c6b84b37")
    read(picker / "features/selectionbar/SelectionBar.kt",
         "5c20a0e8d8518df531a9f7cf214f872d17787f4a7210c8577a49a96a08b8b360")
    (target / "FilesOwnershipUtils.java").write_text(
        owner.replace("androidx.annotation.NonNull", "android.annotation.NonNull"))
    code = (HERE / "RevocationTest.java.in").read_text()
    methods = [method(provider, "private Bundle getResultForRevokeReadGrantForPackage("),
               method(provider, "private static int uidToUserId("),
               method(store, "public static void revokeMediaReadForPackages("),
               method(store, "public static void revokeAllMediaReadForPackages(")]
    (target / "RevocationTest.java").write_text(code.replace("// METHODS", "\n".join(methods)))


def replay(commands):
    # Replay the single owned-media update. Keep untouched files, other packages and
    # a separate user represented even when their IDs appear in the submitted list.
    db = sqlite3.connect(":memory:")
    db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
    db.execute("PRAGMA temp_store=MEMORY")
    db.execute("CREATE TABLE files(_id INTEGER PRIMARY KEY, owner_package_name TEXT,"
               " _user_id INTEGER, generation_modified INTEGER)")
    rows = [(1, "test.owner", 0, 1), (2, "test.peer", 0, 1), (3, "test.other", 0, 1),
            (4, "test.owner", 10, 1), (52, "test.owner", 0, 1), (51, "test.owner", 0, 1)]
    db.executemany("INSERT INTO files VALUES(?,?,?,?)", rows)
    require(len(commands) == 5, "create, two inserts, update and drop required")
    prefixes = ["CREATE TEMPORARY TABLE temp_file_ids_table ", "INSERT INTO temp_file_ids_table ",
                "INSERT INTO temp_file_ids_table ", "UPDATE files SET ", "DROP TABLE temp_file_ids_table"]
    for (sql, args), prefix in zip(commands, prefixes, strict=True):
        require(sql.startswith(prefix), "unexpected SQL operation")
        if sql.startswith("UPDATE"):
            require(db.execute(sql, args).rowcount == 3, "wrong affected row count")
        else:
            db.execute(sql, args)
    expected = [(i, None, user, 42) if i in (1, 2, 51) else (i, package, user, gen)
                for i, package, user, gen in rows]
    require(db.execute("SELECT * FROM files ORDER BY _id").fetchall() == sorted(expected),
            "wrong ownership changes")
    db.close()
    print("PASS SQLite ownership replay across 51 URI inputs, 3 changes and 3 protected rows")


def main():
    if len(sys.argv) != 4:
        sys.exit("test.py FROZEN HOST_DEPS SCRATCH")
    os.umask(0o077)
    frozen, deps, scratch = [Path(p).resolve(strict=True) for p in sys.argv[1:]]
    require(not scratch.is_relative_to(frozen), "separate scratch")
    output = io.StringIO()
    try:
        with redirect_stdout(output):
            host.run(frozen, deps, scratch, lambda target: populate(frozen, target),
                     "com.android.providers.media.RevocationTest")
    finally:
        lines = output.getvalue().splitlines()
        print("\n".join(line.split("SQL_TRIAL ", 1)[0] for line in lines), end="\n")
    replay([json.loads(line.split("SQL_TRIAL ", 1)[1]) for line in lines if "SQL_TRIAL " in line])


if __name__ == "__main__":
    main()
