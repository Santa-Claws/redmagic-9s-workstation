# SPDX-License-Identifier: Apache-2.0
"""Compile both disabled and contrast services jars with the two private router checks."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
base = ROOT / "sdk-core-provider/framework.py"
if sha256(base.read_bytes()).hexdigest() != "28705c63e2c198675f0e5b804119acea1069760a7e20a5f0b9f76621f3114a49":
    raise SystemExit("review services integration drift")
api = run_path(str(base))
check, load, once, pin, PM = (api[k] for k in ("check", "load", "once", "pin", "PM"))
admit = load(ROOT / "sdk-core-admission/test.py",
             "02535b388d2b6427174a7dc651910b77579ed6057efcfd19b29fa92711850e4b")
authority = load(ROOT / "sdk-core-authority/authority.py",
                 "6641ac3b54e748fbaabc412a72ad127f9b9f26272a2a5e5d869b6cb2487a2418")


def calls(text, *names):
    positions = []
    for method in names:
        check(text.count(method) == 1, "expected one call to " + method)
        positions.append(text.index(method))
    check(sorted(positions) == positions, "unexpected call order")


class Integrated(api["Extension"]):
    additions = frozenset((PM + "OwnerAdmission",))

    def prepare(self, work, tree, frozen):
        toggle = super().prepare(work, tree, frozen)
        # Use only production-shaped classes, never the lookup doubles or TrialReceipt.
        staged = admit["sources"](frozen)
        router = once(staged["OwnerRouter"], "REVIEW = true;", "REVIEW = false;")
        check(router == once(toggle.read_text(), "private static boolean eligible(",
                             "static boolean eligible("), "router differs from tested source")
        helper = staged["OwnerReceipt"]
        for old, new in (
            ("final class OwnerReceipt", "public final class OwnerReceipt"),
            ("static final boolean REVIEW = false;", "public static final boolean REVIEW = OwnerRouter.REVIEW;"),
            ("static void append(", "public static void append("),
        ):
            helper = once(helper, old, new)
        receipt = toggle.with_name("OwnerReceipt.java")
        # Compare the complete transformed body to the standalone receipt implementation.
        plain = once(helper, "compare(args, pm, callingUid", "compare(args, callingUid")
        plain = once(plain, "compare(Bundle args, Computer pm,", "compare(Bundle args,")
        plain = once(plain, "\n        if (!OwnerAdmission.consistent(pm, name, app, capture, "
                     "packages.get(name), updated)) return;", "")
        check(plain == receipt.read_text(), "receipt differs outside admission check")
        source = pin(ROOT / "sdk-core-admission/OwnerAdmission.java",
                     "42e406dca55459bdd637ef29312758c42b58d8563a5819516fa0cce77267b784")
        linked = authority["extend"](source.read_text())
        check(sha256(linked.encode()).hexdigest() ==
              "552fd794f978a7600e0c4e8bba650e4a8faff442d117bf03a5895fa0958885eb", "lookup drift")
        with toggle.with_name("OwnerAdmission.java").open("x") as added:
            added.write(linked)
        toggle.write_text(router)
        receipt.write_text(helper)
        return toggle

    def inspect(self, dst, disassemble):
        lookup = disassemble(dst, PM + "OwnerAdmission")
        helper = disassemble(dst, PM + "OwnerReceipt")
        calls(helper, "OwnerPackages.reviewMaps:", "OwnerAdmission.consistent:", "Bundle.putBundle:")
        calls(lookup, "Computer.getProviderInfo:", "Computer.resolveContentProvider:")
        check(lookup.count("Method matches:") == 2 and "OwnerRouter.eligible:" in lookup,
              "must validate both answers with the same predicate")
        for bad in ("clearCallingIdentity", "restoreCallingIdentity", "grantRuntimePermission",
                    "TrialReceipt", "com/android/server/pm/parsing/Lookup."):
            check(bad not in lookup + helper, "unexpected reference " + bad)
        print("Checked component and authority before receipt, both record validations present.")


if __name__ == "__main__":
    if len(sys.argv) != 6:
        sys.exit("framework.py OWNER_LAB SERVICES_SOURCE_RUN JOINED SESSION_SRC DELIVERY")
    os.umask(0o077)
    paths = [Path(v).resolve(strict=True) for v in sys.argv[1:]]
    api["receipt"]["base"]["main"](*paths, extension=Integrated(paths[-1]))
