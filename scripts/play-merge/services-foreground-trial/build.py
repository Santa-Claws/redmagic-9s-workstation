# SPDX-License-Identifier: Apache-2.0
"""Build a disposable foreground client, receiver and synthetic data-only fixtures."""
from hashlib import sha256
from pathlib import Path
from runpy import run_path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def pin(name, expected):
    path = ROOT / name
    if sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("review " + name)
    return path


src = pin("services-read-trial/build.py", "2a1cbd02dc93e5ebc944129ac893a7281f0771e4694db0f57ddfafacbb94a269")
pin("services-read-trial/configuration.py", "14f8d4c81750b8671b3b0af901c8ab5a0b0fe2e9f0131e70e2e4b2b8803804b3")
pin("services-read-trial/admission.py", "37b372b7aacd154f1332d91a3d6f2fae5aec7160936aa423327eb4c9e76592fe")
pin("services-typed-trial/model.py", "ed13da3f53fd773ff12c600662367057e41b5095b6be5adfb70c017c37f25c76")
typed = run_path(str(pin("services-typed-trial/build.py",
                         "afaa5c1e644dfbf9ec1a60e44c1cd212ce7fff8a2ed0010e3a8341797cbc37dc")))
first = run_path(str(pin("services-first-resume/test.py",
                         "99a52a1a1d94943052660b4f4813571b61c9de90298d31f47cac15a01f457729")))
build = run_path(str(src))
check, change, CLIENT = (build[x] for x in ("check", "change", "CLIENT"))
HOLDER = CLIENT + ".holder"


def manifest(client, known, target, fixture):
    check(fixture, "configuration required")
    body = build["manifest"](client, known, target, fixture)
    if client:
        return change(body, ("<application ", '<application android:name=".Launch" '))
    return body


def verify_tree(tree, client, known, target, fixture):
    if client:
        marker = '        A: http://schemas.android.com/apk/res/android:name(0x01010003)=".Launch" (Raw: ".Launch")\n'
        check(tree.index("E: application ") < tree.index(marker) < tree.index("E: activity "), "application class")
        tree = change(tree, (marker, ""))
    build["verify_tree"](tree, client, known, target, fixture)


def extend(config, path, own, delivery, pairs, joined):
    if own != CLIENT:
        return config["extend"](path, own, delivery, pairs, change)
    model = typed["m"]["model"]
    model.__globals__["HOLDER"] = HOLDER
    java = model(joined, delivery, own, pairs)
    check(len(java) == 8 and "Caps.java" in java, "typed inventory")
    for name, body in java.items():
        (path / name).write_text(body)
    review = path / "ReviewSession.java"
    body = first["budget"](first["full"]["adapt"](review.read_text()))
    review.write_text(change(body, ("((Run) context).getIntent().getAction()", "((Launch) context).action()")))
    source = pin("services-first-resume/FirstResume.java",
                 "60ec3e76afdfc027a4bc5e126ee9af47f7a8f8fe8a9921dc060531cf5da84a6a")
    # Only the synthetic package is eligible. The platform source keeps REVIEW=false.
    (path / source.name).write_text(change(source.read_text(),
        ("com.android.internal.gmscompat.review", CLIENT),
        ("REVIEW = false", "REVIEW = true"),
        ('("com.google.android.gms".equals(process) || "com.android.vending".equals(process))',
         f'"{CLIENT}".equals(process)'),
        ("new FirstResume(app, app, process, new ReviewPeer(), ignored -> {}).start();",
         """Launch trial = (Launch) app;
            new FirstResume(trial, trial, process, trial::observe, trial::report).start();""")))
    for name in ("Run.java", "Launch.java"):
        (path / name).write_bytes((HERE / (name + ".in")).read_bytes())


def inspect(config, dex, client, pairs):
    if not client:
        return config["inspect"](dex, client, pairs)
    audit = typed["inspect"]
    audit.__globals__["HOLDER"] = HOLDER
    audit(dex, pairs)
    check(all(name in dex for name in (b"FirstResume", b"onActivityPostResumed", b"onActivityPrePaused",
              b"registerActivityLifecycleCallbacks", b"unregisterActivityLifecycleCallbacks",
              b"ReviewSession", b"TypedReview", b"onPostResume", b"_VERIFIED")), "startup controls")
    check(not any(name in dex for name in (b"typedtrial", b"StartupFlags", b"grantUriPermission", b"sendOrderedBroadcast")),
          "unrelated code")


def main():
    if len(sys.argv) != 8 or sys.argv[-1] != "--sign-trial":
        raise SystemExit("usage: build.py FROZEN STOCK DONOR JOINED DELIVERY OUTPUT --sign-trial")
    _, frozen, stock, donor, joined, delivery, output, _ = sys.argv
    # Reuse the pinned split builder including all its manifest, signer and DEX checks.
    # The isolated namespace adds one caller lifecycle and its expected file count.
    body = src.read_text()
    body = change(body[body.index("def build("):body.index("if __name__ ==")],
        ('config["extend"](src, own, configuration, holder, change)',
         "extend(config, src, own, configuration, holder, joined)"),
        ("len(files) == 9", "len(files) == (17 if client else 9)"),
        ('config["inspect"](dex, client, holder)', "inspect(config, dex, client, holder)"))
    scope = dict(build, manifest=manifest, verify_tree=verify_tree, extend=extend,
                 inspect=inspect, joined=Path(joined).resolve(strict=True))
    exec(compile(body, "<pinned split builder>", "exec"), scope)
    sys.argv = [sys.argv[0], frozen, stock, donor, output, "--configuration", delivery]
    scope["main"]()


if __name__ == "__main__":
    main()
