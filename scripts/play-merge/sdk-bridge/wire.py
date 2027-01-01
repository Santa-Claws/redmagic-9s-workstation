"""Regenerate app-local IPC Java and verify equivalence against the platform side."""
import re
from subprocess import run

from generate import G, PACKAGE, files, regular, check, replace

NAMES = ("IClientOfGmsCore2Gca", "IEmulatedSettingObserver", "IGca2Gms",
         "IGms2Gca", "fileservice/IFileProxyService")
SDK = ("IEmulatedSettingObserver", "fileservice/IFileProxyService")
LOCAL = PACKAGE + "/wire"
OLD, NEW = G.replace("/", "."), LOCAL.replace("/", ".")


def compare(platform, local, name):
    descriptor = OLD + "." + name.replace("/", ".")

    def body(text):
        header, marker, rest = text.partition("*/\n")
        check(marker and header.startswith("/*\n * This file is auto-generated.") and
              'DESCRIPTOR = "' + descriptor + '";' in rest, "unexpected AIDL header or descriptor")
        check(NEW not in "".join(re.findall(r'"[^"]*"', rest)), "local namespace leaked into wire literals")
        return rest
    ref = body(platform)
    actual = body(local)
    tokens = actual.replace('DESCRIPTOR = "' + descriptor + '";', "")
    check(OLD not in tokens.replace(OLD + ".GmsCompatConfig", "") and
          NEW + ".GmsCompatConfig" not in tokens, "unexpected type relocation")
    check(NEW not in ref and NEW in actual and actual.replace(NEW, OLD) == ref,
          "generated Java drift: " + name)
    return ref.count("static final int TRANSACTION_")


def compile_wire(core, fw, work, aidl, pre, sdk, cc, opts):
    sources = work / "contracts"
    originals, local = [], []
    for name in NAMES:
        path = G + "/" + name + ".aidl"
        src = regular(fw if (fw / path).exists() else core, path)
        originals.append(src)
        dst = sources / LOCAL / (name + ".aidl")
        local.append(dst)
        dst.parent.mkdir(parents=True, exist_ok=True)
        package, _, stem = name.replace("/", ".").rpartition(".")
        suffix = "." + package if package else ""
        text = replace(src.read_text(), "package " + OLD + suffix + ";",
                       "package " + NEW + suffix + ";")
        for dep in NAMES:
            target = "." + dep.replace("/", ".") + ";"
            text = text.replace("import " + OLD + target, "import " + NEW + target)
        marker = ("oneway " if stem == "IEmulatedSettingObserver" else "") + "interface " + stem + " {"
        dst.write_text(replace(text, marker, '@Descriptor(value="' + OLD + suffix + "." + stem +
                               '")\n' + marker))

    args = [aidl, "--lang=java", "--min_sdk_version=36", "-p" + str(pre)]
    inc = ["-I" + str(fw), "-I" + str(core)]
    run([*args, *inc, "-oref", *originals], **opts)
    run([*args, "-I" + str(sources), *inc, "-oapp-ipc", *local], **opts)
    generated = work / "app-ipc"
    expected = sorted(LOCAL + "/" + n + ".java" for n in NAMES)
    check(files(generated) == expected, "unexpected IPC output")
    transactions = 0
    for name in NAMES:
        platform = regular(work / "ref", G + "/" + name + ".java").read_text()
        java = regular(generated, LOCAL + "/" + name + ".java").read_text()
        count = compare(platform, java, name)
        check(count > 0, "no transactions in " + name)
        if name == "IEmulatedSettingObserver":
            for old, new in [('DESCRIPTOR = "', 'DESCRIPTOR = "wrong.'),
                             ('FIRST_CALL_TRANSACTION + 0', 'FIRST_CALL_TRANSACTION + 1'),
                             ('IBinder.FLAG_ONEWAY', '0'), ('writeInt(ownerUid)', 'writeInt(0)')]:
                changed = replace(java, old, new)
                try:
                    compare(platform, changed, name)
                except ValueError:
                    continue
                raise ValueError("accepted a mutated " + old)
        transactions += count
        print(name, count)
    check(transactions == 32, "transaction count drift")
    run([*cc, "--release", "17", "-proc:none", "-cp", sdk, "-d", "public-ipc",
         *(generated / LOCAL / (n + ".java") for n in SDK)], **opts)
    print("SDK-only interfaces", len(SDK), "matched transactions across all interfaces", transactions)
    return [generated / n for n in expected]


def adapt(src):
    imports = {
        "PrivSettings.kt": [NAMES[1]],
        "BinderGms2Gca.kt": list(NAMES[1:]),
        "BinderClientOfGmsCore2Gca.kt": [NAMES[0], NAMES[4]],
    }
    for file, names in imports.items():
        source = regular(src / PACKAGE, file)
        text = source.read_text()
        for name in names:
            suffix = "." + name.replace("/", ".") + "\n"
            text = replace(text, "import " + OLD + suffix, "import " + NEW + suffix)
        source.write_text(text)

    # Only inline the market intent construction. Keep the OS package identity
    # gate before this expression even though that still needs a private API.
    ui = regular(src / PACKAGE, "configui/BaseGosConfigFragment.kt")
    gate = "if (pkgManager.getAppInfoOrNull(PackageId.PLAY_STORE_NAME)?.ext()?.packageId == PackageId.PLAY_STORE) {"
    text = replace(ui.read_text(), "import android.app.compat.gms.GmsUtils\n", "")
    indent = "\n                    "
    ui.write_text(replace(text, gate + indent + "pref.intent = GmsUtils.createAppPlayStoreIntent(pkgName)",
                          gate + indent + 'pref.intent = Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=" + pkgName))'
                          + indent + '    .setPackage("com.android.vending")'))
