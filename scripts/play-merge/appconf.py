#!/usr/bin/env python3
"""Remove donor hardening config from a disposable --drop-config-api output."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from trim import check, digest, read_tree, remove, replace_block

INPUT = "27603ecf492680de412d22dde5a85f6fc2f3256e738491e365f75687240b7963"
BASE = "frameworks/base/"
SERVER = BASE + "services/core/java/com/android/server/"
STOCK = {
    BASE + "proto/Android.bp": "b6de8fc747c5d36292dacc6ca5b3cede010ce843af2b14a059991ee190fd6bf9",
    BASE + "services/Android.bp": "d5c851ce2c471b90b191b05229af44e94da751784b82d2025cbbbb1a00dff86d",
}


def transform(frozen, before):
    check(digest(before) == INPUT, "expected the pinned --drop-config-api output")
    after = before.copy()
    for name, pin in STOCK.items():
        src = (frozen / name).read_bytes()
        check(sha256(src).hexdigest() == pin, name)
        after[name] = src

    # Only the reader ran at this init site. Keep the separate parsing suppliers.
    boot = BASE + "services/java/com/android/server/SystemServer.java"
    after[boot] = remove(before[boot],
        b"\n            com.android.server.ext.SystemServerExt.init(mSystemContext, mPackageManagerService);\n")
    # The donor-only delayed-action base is the sole other user of SystemServerExt.
    for cls in ("AppCompatConf", "SystemServerExt", "DelayedConditionalAction"):
        name = SERVER + "ext/" + cls + ".java"
        check(not (frozen / name).exists(), name)
        del after[name]
    impl = BASE + "core/java/com/android/internal/pm/parsing/pkg/PackageImpl.java"
    after[impl] = remove(before[impl],
        b"\n    public long cachedCompatConfigVersionCode;\n    public Object cachedCompatConfig;\n")
    ext = SERVER + "pm/ext/PackageExt.java"
    data = remove(before[ext], b"import com.android.server.ext.AppCompatConf;\n")
    data = remove(data, b"import com.android.server.os.nano.AppCompatProtos;\n")
    # Preserve the existing parcel layout and the exact no-config behavior.
    after[ext] = replace_block(data, b"        AppCompatProtos.CompatConfig compatConfig =",
        b"    }\n\n    public void writeToParcel(", b'''        if (this == DEFAULT) {
            return AppInfoExt.DEFAULT;
        }
        return new AppInfoExt(packageId, flags, 0L);
''')
    forbidden = (b"AppCompatConf.", b"AppCompatProtos", b"app_compat_configs.pb",
                 b"app.grapheneos.AppCompatConfig", b'"AppCompatConfig"', b"app_compat_config_proto",
                 b"cachedCompatConfig", b"SystemServerExt", b"DelayedConditionalAction")
    for name, data in after.items():
        check(not any(key in data for key in forbidden), name)
    return after


def run_stage(transformer, description):
    parser = ArgumentParser(description=description)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("review_root", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    frozen = args.frozen.resolve(strict=True)
    root = args.review_root
    if (root / "review").is_dir():
        root /= "review"
    check(not root.is_symlink(), root)
    root = root.resolve(strict=True)
    check(not root.is_relative_to(frozen) and not frozen.is_relative_to(root), "overlapping trees")
    before = read_tree(root)
    after = transformer(frozen, before)
    print("Review output digest:", digest(after))
    if args.dry_run:
        return
    changed = [n for n in before if before[n] != after.get(n)]
    with TemporaryDirectory(dir=root) as tmp:
        for name in changed:
            if name in after:
                dest = Path(tmp) / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(after[name])
        for name in changed:
            if name in after:
                (Path(tmp) / name).replace(root / name)
            else:
                (root / name).unlink()
    check(read_tree(root) == after, "post-write mismatch, discard the disposable copy")


if __name__ == "__main__":
    run_stage(transform, __doc__)
