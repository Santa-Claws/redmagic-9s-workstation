"""Mutate a synthetic Veridex record set without loading any Android or Google binary."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_core import protocol
from linked import PARENTS, verify_flags


def fixture():
    direct = [f"Lexample/Visible;->method{i}()Z" for i in range(406)]
    parents = [f"->field{i}:I" for i in range(13)]
    links = [f"Linking sdk,test-api {n}" for n in direct]
    links += ["Linking invalid Landroid/os/RemoteException;" + suffix for suffix in parents]
    reflect = "Landroid/os/Build$VERSION;->SDK_INT"
    links.append("Reflection sdk,test-api " + reflect)
    api = set(direct) | {"Ljava/lang/Throwable;" + suffix for suffix in parents} | {reflect + ":I"}
    return "".join(f"#{i}: {line} use(s):\n" for i, line in enumerate(links, 1)), api


def test():
    report, public = fixture()
    verify_flags(report, public, PARENTS)
    rejected = 0

    def reject(text=report, api=public, parents=PARENTS):
        nonlocal rejected
        try:
            verify_flags(text, api, parents)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("accepted a changed SDK member set")

    for before, after in (
        ("#8:", "#9:"), ("sdk,test-api", "blocked"), ("sdk,test-api", "sdk,blocked"),
        ("->method1()", "->method0()"), ("->method0()Z", "->method0()V"),
        ("->field1:I", "->field1:J"), ("Landroid/os/RemoteException;", "Landroid/os/Unknown;"),
        ("SDK_INT", "HIDDEN"), ("Reflection sdk,test-api", "Reflection invalid"),
        ("Linking invalid", "Linking sdk,test-api"),
    ):
        assert before in report
        reject(report.replace(before, after, 1))
    reject(report.split("#420:")[0])
    reject(report + "#421: Reflection blocked Lx;->a use(s):\n")
    reject(parents={k: v for k, v in PARENTS.items() if k != "android/util/AndroidException"})
    for member in public:
        reject(api=public - {member})
    reject(api=public | {"Landroid/os/RemoteException;->field0:I"})
    if rejected != 434:
        raise AssertionError("incomplete negative suite")
    print("Rejected", rejected, "changed member, owner, flag or reflection cases")


if __name__ == "__main__":
    test()
