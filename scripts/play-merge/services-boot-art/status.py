"""Pinned OAT 265 class statuses, following runtime/oat/oat_file.cc."""
from collections import Counter
from struct import unpack_from
from zipfile import ZipFile


class Skip:
    def add(self, symbol):
        pass


def read(oats, jars, dex):
    # OatHeader, OatDexFile and GetOatClass. These are trusted build outputs.
    entries = {}
    for oat in oats:
        elf = oat.read_bytes()
        start = elf.index(b'oat\n265\0')
        data = memoryview(elf)[start:]
        count, pos, _, base = unpack_from('<IIII', data, 20)
        if base != start:
            raise ValueError('OAT base')
        for _ in range(count):
            length, = unpack_from('<I', data, pos)
            pos += 4
            name = bytes(data[pos:pos + length]).decode()
            pos += length
            # DEX magic, ZIP CRC, signature, dex offset, class offsets, lookup and
            # layout offsets, then six index-to-BSS mapping offsets.
            magic, crc, signature, offset, table = unpack_from('<8sI20sII', data, pos)
            if offset or name in entries:
                raise ValueError('embedded or duplicate DEX')
            entries[name] = data, table, magic, crc, signature
            pos += 72

    states = {}
    print(len(entries), 'OAT dex records')
    for location, jar in jars.items():
        with ZipFile(jar) as z:
            for entry in z.infolist():
                if not entry.filename.endswith('.dex'):
                    continue
                key = location if entry.filename == 'classes.dex' else location + '!' + entry.filename
                data, table, magic, crc, signature = entries.pop(key)
                raw = z.read(entry)
                if (magic, crc, signature) != (raw[:8], entry.CRC, raw[12:32]):
                    raise ValueError('OAT/DEX mismatch')
                parents = {}
                dex(raw, parents, Skip())
                for i, cls in enumerate(parents):
                    off, = unpack_from('<I', data, table + i * 4)
                    status, kind = unpack_from('<HH', data, off)
                    if cls in states or not off or status > 15 or kind > 2:
                        raise ValueError('unexpected class metadata')
                    states[cls] = status
    if entries:
        raise ValueError('unmatched OAT records')
    print(len(states), 'defined classes', sorted(Counter(states.values()).items()))
    return states
