#!/usr/bin/env python3
"""Require no-op role entry points in the compiled review variant."""
from pathlib import Path
from subprocess import check_output
import re
import sys


def inspect(folder, class_name, methods):
    text = check_output(["javap", "-p", "-c", "-classpath", str(Path(sys.argv[1]) / folder),
                         class_name], text=True)
    for signature, ops in methods.items():
        start = " " + signature + ";\n    Code:\n"
        if text.count(start) != 1:
            sys.exit("Missing disabled method " + signature)
        block = text.split(start, 1)[1].split("\n\n", 1)[0]
        code = re.findall(r"^\s*\d+: (\S+)", block, re.M)
        if code != ops.split():
            sys.exit("Unexpected instructions in " + signature + " " + repr(code))


inspect("classes", "android.app.compat.gms.GmsCompat", {
    "maybeEnable(android.content.Context)": "return",
    "isEnabledFor(int, java.lang.String, boolean)": "iconst_0 ireturn",
    "isEnabledFor(java.lang.String, int, boolean)": "iconst_0 ireturn",
})
inspect("classes", "android.app.ActivityThreadHooks", {
    "instantiateService(java.lang.String)": "aconst_null areturn",
})
inspect("server", "com.android.server.pm.ext.PackageExtInit", {"run()": "return"})
print("Five compiled compatibility entry points confirmed dormant")
