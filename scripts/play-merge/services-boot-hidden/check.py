"""Read the ART hiddenapi_class_data_item in pinned classic platform DEX files."""
from functools import lru_cache
from struct import unpack_from
from zipfile import ZipFile


class Symbols(list):
    add = list.append


@lru_cache(maxsize=64)
def expected(labels):
    # ApiList::FromNames(), Combine() in art/libartbase/base/hiddenapi_flags.h.
    values = ('sdk', 'unsupported', 'blocked', 'max-target-o', 'max-target-p',
              'max-target-q', 'max-target-r', 'max-target-s')
    tags = set(labels.split(','))
    base = tags.intersection(values)
    extra = tags.difference(values).difference(
        {'core-platform-api', 'test-api', 'public-api', 'system-api', 'removed', 'lo-prio'})
    if extra or not (len(base) == 1 or base in ({'sdk', 'unsupported'}, {'sdk', 'max-target-r'})):
        raise ValueError('review labels ' + labels)
    return (min(map(values.index, base)) | (16 if 'core-platform-api' in tags else 0)
            | (32 if 'test-api' in tags else 0))


def members(data, parse):
    def word(off):
        return unpack_from('<I', data, off)[0]

    def uleb(off):
        value = 0
        for shift in range(0, 35, 7):
            byte = data[off]
            off += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value, off
        raise ValueError('invalid ULEB128')

    symbols = Symbols()
    parse(data, {}, symbols)
    table = word(52)
    section, = [word(p + 8) for p in range(table + 4, table + 4 + 12 * word(table), 12)
                if word(p) == 0xf000]
    end = section + word(section)
    if end > len(data):
        raise ValueError('invalid ART section')
    for i in range(word(96)):
        pos = word(word(100) + 32 * i + 24)
        relative = word(section + 4 + 4 * i)
        flags = section + relative
        if not pos:
            if relative:
                raise ValueError('ART flags without class data')
            continue
        sizes = []
        for _ in range(4):
            size, pos = uleb(pos)
            sizes.append(size)
        for group, size in enumerate(sizes):
            # Encoded fields and methods each use two delta-coded lists.
            index = word(80) if group >= 2 else 0
            for _ in range(size):
                delta, pos = uleb(pos)
                index += delta
                _, pos = uleb(pos)  # access_flags
                if group >= 2:
                    _, pos = uleb(pos)  # code_off
                code = 0
                if relative:
                    code, flags = uleb(flags)
                    if flags > end:
                        raise ValueError('truncated ART flags')
                yield symbols[index], code


def verify(final, labels, additions, parse):
    seen = set()
    with ZipFile(final) as jar:
        for name in jar.namelist():
            if name.endswith('.dex'):
                for member, code in members(jar.read(name), parse):
                    if member in seen or code != expected(labels[member]):
                        raise ValueError('unexpected ART flags or duplicate member ' + member)
                    seen.add(member)
    if not set(additions).issubset(seen):
        raise ValueError('missing added member')
    print('checked', len(seen), 'encoded members including', len(additions), 'additions')
