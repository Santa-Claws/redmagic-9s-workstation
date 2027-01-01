"""Make distinct Android 16 descriptors for a strict subset of 1011, never upstream bodies."""
from hashlib import sha256
from pathlib import Path
import re

HOLDER = "696e2af0cfd9ecdbd38266e4e06d182014b1b33b51f1197c8737a9cd1278d2fd"
MAIN = "IGms2Gca"
CLIENT = "IClientOfGmsCore2Gca"
BASE = "com.android.internal.gmscompat"
APP = "app.grapheneos.gmscompat"
SIDE = {"receiver": APP + ".wire", "caller": BASE + ".review"}
PINS = {
    MAIN: "53a247117d5b5c2d297b8de0f1c6c314abbcd1b51d876e416d9f52e1c6b2ce74",
    CLIENT: "6ba8a332fdb456cdce7bcb8cadbb19f0fa849e6ead46d7d37259c87962c45f40",
}
# Keep upstream zero-based offsets explicit. No BinderDef, hidden parcelables or reverse RPC.
SHAPES = {
    MAIN: [(0, "GmsCompatConfig connect(String packageName, String processName, IBinder processBinder)",
            "long connect(String packageName, String processName, IBinder processBinder)"),
           (13, "GmsCompatConfig getConfig()", "long getConfig()")],
    CLIENT: [(0, "@nullable BinderDef maybeGetBinderDef(String callerPkg, int processState, String ifaceName)",
              "int noteBinderUse(String callerPkg, int processState, String ifaceName)")],
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def pinned(file, digest):
    check(file.is_file() and not file.is_symlink()
          and sha256(file.read_bytes()).hexdigest() == digest, "review " + file.name)
    return file


def signature(name):
    return "interface " + name + " {\n" + "".join(
        f"    {reduced} = {index};\n" for index, _, reduced in SHAPES[name]) + "}\n"


def descriptor(name):
    scope = "1011\n" + HOLDER + "\n" + PINS[name] + "\n" + signature(name)
    return BASE + "." + name + ".Owner1011V1_" + sha256(scope.encode()).hexdigest()


def write(file, value):
    file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with file.open("x") as out:
        out.write(value)
    return file


def path(package):
    return Path(*package.split("."))


def prepare(donor, out, invoke, compiler):
    for name in (MAIN, CLIENT):
        src = donor / "core/java" / path(BASE) / (name + ".aidl")
        text = pinned(src, PINS[name]).read_text()
        body = text.split("interface " + name + " {", 1)[1].split("}", 1)[0]
        body = re.sub(r"//[^\n]*", "", body)
        methods = [" ".join(m.split()) for m in body.split(";") if m.strip()]
        check(len(methods) == (20 if name == MAIN else 4), "upstream count")
        for i, expected, _ in SHAPES[name]:
            check(methods[i] == expected, "review upstream method or position")
        controls = []
        for side, package in SIDE.items():
            folder = out / "contracts" / side
            code = f'package {package};\n@Descriptor(value="{descriptor(name)}")\n' + signature(name)
            file = write(folder / path(package) / (name + ".aidl"), code)
            dest = out / side
            invoke(compiler, "--lang=java", "--min_sdk_version=36", "--omit_invocation", "-I", folder, "-o", dest, file)
            generated = (dest / path(package) / (name + ".java")).read_text()
            check(generated.count('"' + descriptor(name) + '"') == 1, "descriptor mismatch")
            for index, _, method in SHAPES[name]:
                key = method.split()[1].split("(")[0]
                assignment = f"TRANSACTION_{key} = (android.os.IBinder.FIRST_CALL_TRANSACTION + {index});"
                check(generated.count(assignment) == 1, "transaction ordinal mismatch")
            check(generated.count("static final int TRANSACTION_") == len(SHAPES[name]), "extra method")
            controls.append(generated.replace(package + "." + name, "WIRE." + name)
                            .replace("package " + package + ";", "package WIRE;"))
        check(controls[0] == controls[1], "unequal generated sides")
