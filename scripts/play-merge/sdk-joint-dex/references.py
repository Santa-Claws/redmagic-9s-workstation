"""Limited symbolic comparisons for the pinned standard DEX streams in replay.py."""
from struct import unpack_from
from zipfile import ZipFile


def collect(jar, parents, symbols):
    with ZipFile(jar) as source:
        for n in source.namelist():
            if n.endswith(".dex"):
                dex(source.read(n), parents, symbols)


def dex(data, parents, symbols):
    def read(fmt, off):
        return unpack_from("<" + fmt, data, off)

    def rows(offset, size):
        count, start = read("II", offset)
        return range(start, start + count * size, size)

    def text(idx):
        pos, = read("I", strings + 4 * idx)
        while data[pos] >= 128:
            pos += 1
        return data[pos+1:data.index(0, pos+1)].decode("utf8")

    def names(off):
        if not off:
            return ()
        count, = read("I", off)
        return tuple(types[k] for k in read(str(count) + "H", off + 4))

    strings, = read("I", 60)
    types = [text(read("I", p)[0]) for p in rows(64, 4)]
    for p in rows(96, 32):
        owner, _, base, interfaces = read("IIII", p)
        if types[owner] in parents:
            raise ValueError("duplicate boot type")
        parents[types[owner]] = names(interfaces) + (() if base == 0xffffffff else (types[base],))
    protos = []
    for p in rows(72, 12):
        _, result, args = read("III", p)
        protos.append("(" + "".join(names(args)) + ")" + types[result])
    for offset in (80, 88):
        for p in rows(offset, 8):
            owner, typ, name = read("HHI", p)
            suffix = ":" + types[typ] if offset == 80 else protos[typ]
            symbols.add(types[owner] + "->" + text(name) + suffix)


def compare(boot, replacements, stock, candidate):
    # DEX identifiers contain both referenced and declared members.
    before, after, parents = set(), set(), {}
    removed = stock.keys() - candidate.keys()
    for name, jar in boot.items():
        if name in replacements:
            collect(jar, {}, before)
            collect(replacements[name], parents, after)
        else:
            unchanged = set()
            collect(jar, parents, unchanged)
            if removed & unchanged:
                raise ValueError("removed member still referenced by other boot module")

    def resolves(name):
        owner, _, member = name.partition("->")
        pending, visited = [owner], set()
        while pending:
            cls = pending.pop()
            if cls in visited:
                continue
            visited.add(cls)
            if cls + "->" + member in candidate:
                return True
            if not member.startswith("<"):
                pending.extend(parents.get(cls, ()))
        return False

    novel = after - before
    unresolved = {x for x in novel if not resolves(x)}
    print(len(novel), "new member IDs,", len(unresolved), "unresolved by descriptor")
    if unresolved or removed & after:
        raise ValueError("unresolved member or retained removed ID " + repr(sorted(unresolved)[:6]))
    print(len(boot), "boot inputs checked for duplicate owners and references to removed members.")
