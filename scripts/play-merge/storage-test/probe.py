"""Exercise donor filters and existing Lineage media grants separately."""
from hashlib import sha256
from pathlib import Path
import sqlite3
import sys


def prepare(orig, scopes):
    root = orig / "packages/providers/MediaProvider/src/com/android/providers/media"
    provider = (root / "MediaProvider.java").read_bytes()
    if sha256(provider).hexdigest() != "a3e8736f0e12a66b7e7f557872f78f16ed5141bffb8b4e79e9367ace26c260ca":
        raise ValueError("Recheck MediaProvider before updating the fixture")
    provider = provider.decode()
    identity = (scopes / "LocalCallingIdentity.java").read_text()
    stock = (root / "LocalCallingIdentity.java").read_text()

    def method(source, start):
        offset = source.index("    " + start)
        return source[offset:source.index("\n    }", offset) + 6]

    selected = method(identity, "public boolean checkCallingPermissionUserSelected(")
    if selected not in stock:
        raise ValueError("Lineage selected media permission check differs")
    template = Path(__file__).with_name("Fixture.java.in").read_text()
    for marker, body in {
        "// SELECTED": selected,
        "// CACHE": identity[identity.index("    // no need for volatile (write-once field guarded by storageScopesResolved)"):
                             identity.rindex("}")],
        "// GLOBAL": method(provider, "private boolean checkCallingPermissionGlobal("),
        "// URI": method(provider, "private boolean isUriPermissionGranted("),
    }.items():
        if template.count(marker) != 1:
            raise ValueError(marker)
        template = template.replace(marker, body)
    Path("Fixture.java").write_text(template)


def verify():
    clauses = {}
    for key in ("selected", "thumb", "latest", "read", "write", "reduced"):
        emitted, sql = sys.stdin.readline().strip().split(" ", 1)
        if emitted != key:
            raise ValueError("unexpected storage fixture output")
        clauses[key] = sql
    if sys.stdin.read().strip() != "complete":
        raise ValueError("incomplete storage fixture")

    db = sqlite3.connect(":memory:")
    db.executescript("""
        CREATE TABLE media(_id INTEGER, image_id INTEGER, _data TEXT);
        INSERT INTO media VALUES
            (11, 12, '/synthetic/it''s.jpg'),
            (12, 13, '/synthetic/set%_1/a.jpg'),
            (13, 14, '/synthetic/set%_1/sub/b.jpg'),
            (14, 11, '/synthetic/set%_10/private.jpg'),
            (15, 15, '/synthetic/setXX1/private.jpg'),
            (16, 16, '/synthetic/it''s.jpg.bak');
        CREATE TABLE media_grants(file_id INTEGER, owner_package_name TEXT,
                                  package_user_id INTEGER, generation_granted INTEGER);
        INSERT INTO media_grants VALUES
            (11, 'test.synthetic', 0, 100),
            (12, 'test.synthetic', 0, 101),
            (13, 'test.other', 0, 102),
            (14, 'test.synthetic', 10, 103);
    """)

    def expect(key, ids):
        rows = db.execute(f"SELECT _id FROM media WHERE ({clauses[key]}) ORDER BY _id")
        if [row[0] for row in rows] != ids:
            raise ValueError(f"unexpected synthetic rows for {key}")

    expect("selected", [11, 12])
    expect("thumb", [11, 14])
    expect("latest", [12])
    db.execute("DELETE FROM media_grants WHERE file_id=12")
    expect("selected", [11])
    expect("thumb", [14])
    expect("latest", [11])
    db.execute("DELETE FROM media_grants WHERE file_id=11")
    for key in ("selected", "thumb", "latest"):
        expect(key, [])
    expect("read", [11, 12, 13])
    expect("write", [12, 13])
    expect("reduced", [12, 13])
    print("Storage host checks passed (12 SQLite results, synthetic URI and permission checks).")
    print("Revocation caveat confirmed: old identity and process state remain cached in this fixture.")


if __name__ == "__main__":
    if sys.argv[1:] == ["verify"]:
        verify()
    elif len(sys.argv) == 4 and sys.argv[1] == "prepare":
        prepare(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise SystemExit("use storage-test.sh")
