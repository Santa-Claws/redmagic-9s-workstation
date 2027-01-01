"""Compare resolved method bodies and class metadata of the two pinned Settings builds."""
from hashlib import sha256
from collections import Counter
import re
from subprocess import Popen, PIPE


def check(value, msg):
    if not value:
        raise ValueError(msg)


def inventory(tool, apk, ids, previous=None):
    """Digest method bodies with relative instructions and resolved names, ignoring DEX offsets."""
    classes, methods, calls = {}, {}, Counter()
    resource_names = {str(int(k, 16)).encode(): v.encode() for k, v in ids.items()}
    op_index = re.compile(rb" // (?:type|method|field|string|proto)@[0-9a-f]+$")
    entry = re.compile(rb"      name +: '([^\n]+)'\n      type +: '([^\n]+)'")
    item = re.compile(rb"^    #\d+\s+: \(in L[^\n]+\)\n", re.M)
    indirect = re.compile(rb"^  (?:Direct|Virtual) methods +-.*\n", re.M)

    def finish(block):
        if not block:
            return
        lines = b''.join(block)
        pieces = indirect.split(lines)
        check(len(pieces) == 3, "invalid class layout")
        name = block[0].split(b"'")[1]
        check(name not in classes, "duplicate class")
        fields = pieces[0]
        if name.endswith(b"/R$string;"):
            fields = re.sub(rb"(?m)^      value +: (\d+)$",
                            lambda m: resource_names[m[1]], fields)
        classes[name] = sha256(fields).digest()
        for segment in pieces[1:]:
            for part in item.split(segment)[1:]:
                member = entry.match(part)
                check(member is not None, "missing method name")
                key = name + b'.' + member[1] + b':' + member[2]
                check(key not in methods, "duplicate method")
                part = part.rstrip()
                methods[key] = sha256(part).digest()
                if previous and previous.get(key) != methods[key]:
                    calls.update(re.findall(
                        rb"invoke-\S+ .*?}, Landroid/(?:net/(?:ConnectivityManager|NetworkPolicyManager)"
                        rb"|app/AppOpsManager);\.(\w+):", part))

    block = []
    with Popen([tool, "-d", "-n", apk], stdout=PIPE) as proc:
        for line in proc.stdout:
            if line.startswith(b"  Class descriptor"):
                finish(block)
                block = [line]
            elif line.startswith(b"  source_file_idx"):
                finish(block)
                block = []
            elif block:
                if line[:1] != b" " and line[:1] != b"\n":
                    prefix, sep, line = line.partition(b"|")
                    check(sep and b":" in prefix, "unexpected opcode line " + prefix[:50].decode())
                    if line.startswith(b"["):
                        continue
                    if b" // " in line:
                        line = op_index.sub(b"", line)
                block.append(line)
        check(proc.wait(timeout=60) == 0, "dexdump failed")
    finish(block)
    check(len(methods) > 100000, "missing methods")
    return classes, methods, calls


def compare(tool, previous, candidate, tables, definitions, list_methods):
    a, x, _ = inventory(tool, previous, tables[0])
    b, y, calls = inventory(tool, candidate, tables[1], x)
    check((set(a), set(b)) == definitions, "incomplete class disassembly")
    added, lost = y.keys() - x.keys(), x.keys() - y.keys()
    changed = {k for k in x.keys() & y.keys() if x[k] != y[k]}
    fields = {k for k in a.keys() & b.keys() if a[k] != b[k]}
    if list_methods:
        for title, delta in (("fields", fields), ("added", added),
                             ("removed", lost), ("changed", changed)):
            for key in sorted(delta):
                print(title, key.decode("ascii", "backslashreplace"))
    check((len(x), len(y), len(added), len(lost), len(changed)) ==
          (150968, 151039, 82, 11, 15), "unexpected method delta")
    check(fields == {b"Lcom/android/settings/" + k + b";" for k in (
        b"R$string", b"applications/AppStorageSettings", b"datausage/AppDataUsage",
        b"applications/AppStorageSettings$$ExternalSyntheticLambda2")}, "class field changes")
    check(calls == Counter({b"getUidPolicy": 3, b"registerDefaultNetworkCallbackForUid": 1,
                            b"unregisterNetworkCallback": 1, b"checkOpNoThrow": 1}),
          "review changed Android network and AppOps calls")
    print(f"PASS {len(a)} → {len(b)} classes and {len(x)} → {len(y)} resolved methods")
    print("PASS 82 added, 11 removed, 15 changed. Class metadata and policy calls match.", flush=True)
