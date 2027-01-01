"""Descriptor checks scoped to the pinned revision 6 report."""
from collections import Counter
import re
from zipfile import ZipFile

from check import absent_types, check, FLAGS, inspect, pinned, regular


def classify(frozen, stock, dex, members, data):
    sdk = pinned(frozen, "prebuilts/sdk/36/public/android.jar",
                 "d9eb9da824d9e247a352f570f01e1169e725b2954bca9e283a71786c59b59f9a")
    with ZipFile(sdk) as z:
        absent = absent_types(dex, set(z.namelist()))
    owners = {member.partition("->")[0] for member in members}
    check(len(absent) == 16 and absent - owners == {"Landroid/database/IContentObserver;"},
          "unknown platform types")
    with regular(stock, FLAGS).open() as stream:
        public = {s.partition(",")[0] for s in stream if "public-api" in s.strip().split(",")[1:]}
    inspect(data, public)
    # Declaring types for these exact inherited descriptors, not a general resolver.
    parents = {
        "android/os/Bundle": "android/os/BaseBundle",
        "android/os/RemoteException": "java/lang/Throwable",
        "java/lang/Exception": "java/lang/Throwable",
        "java/lang/LinkageError": "java/lang/Throwable",
        "java/util/concurrent/ExecutorService": "java/util/concurrent/Executor",
        "com/android/internal/gmscompat/IGca2Gms": "android/os/IInterface",
        "android/ext/settings/app/AswBlockPlayIntegrityApi": "android/ext/settings/app/AppSwitch",
    }
    groups = Counter()
    for label, name in re.findall(r"^#\d+: Linking (\S+) (\S+) use", data, re.M):
        if label != "invalid":
            check(label.startswith("sdk,") and name in public, "restricted " + name)
            groups["stock"] += 1
        elif name in members:
            groups["candidate"] += 1
        elif name.startswith(("Lkotlin/", "Lkotlinx/", "Landroidx/", "Lcom/android/settingslib/",
                              "Lcom/google/android/material/")):
            groups["dependency"] += 1
        else:
            owner, desc = name[1:].split(";->")
            if owner in ("android/content/pm/ActivityInfo", "android/content/pm/ServiceInfo",
                         "android/content/pm/ApplicationInfo"):
                parent = "android/content/pm/" + ("PackageItemInfo" if desc.startswith(("name:", "packageName:"))
                                                  else "ComponentInfo")
            else:
                parent = parents[owner]
            inherited = f"L{parent};->{desc}"
            if inherited in public:
                groups["stock inherited"] += 1
            else:
                check(inherited in members, "unknown " + name)
                groups["candidate inherited"] += 1
    print(dict(groups))
    check(groups == {"stock": 491, "candidate": 42, "dependency": 162, "stock inherited": 22,
                     "candidate inherited": 1}, "changed reference coverage")
    print("16 platform types absent from SDK 36 including IContentObserver. Keep module disabled.")
