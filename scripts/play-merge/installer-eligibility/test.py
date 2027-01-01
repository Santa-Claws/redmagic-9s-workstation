"""Run original parser decisions against synthetic typed inputs in a disposable host JVM."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

PIN = '50428e406310bd062e8520ceff92e5baf152ed0894c4f19401a003bcc74ffab5'


def assemble(data):
    if sha256(data).hexdigest() != PIN:
        raise ValueError('Review changed Lineage permission parser before running')
    lines = data.decode().splitlines(keepends=True)
    template = Path(__file__).with_name('Trial.java.in').read_text()
    for name, start, end in [('APPLICATION', 184, 184), ('TAGS', 210, 212),
                             ('LIMITS', 303, 313), ('SPLIT', 800, 816),
                             ('BASE', 1128, 1131), ('PARSE', 1389, 1608),
                             ('IMPLICIT', 3219, 3236)]:
        marker = '/*' + name + '*/'
        if template.count(marker) != 1:
            raise ValueError('Invalid template')
        template = template.replace(marker, ''.join(lines[start-1:end]))
    return template


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen', type=Path)
    root = parser.parse_args().frozen.resolve()
    jdk = root / 'prebuilts/jdk/jdk21/linux-x86/bin'
    data = (root / 'frameworks/base/core/java/com/android/internal/pm/pkg/parsing/'
            'ParsingPackageUtils.java').read_bytes()
    try:
        assemble(data + b' ')
    except ValueError:
        pass
    else:
        raise AssertionError('source mutation accepted')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'Trial.java'
        path.write_text(assemble(data))
        subprocess.run([jdk / 'javac', '-J-Xmx128m', '-J-XX:ActiveProcessorCount=1',
                        '-proc:none', '-d', tmp, path], cwd=tmp, check=True, timeout=45)
        subprocess.run([jdk / 'java', '-Xmx64m', '-XX:ActiveProcessorCount=1',
                        '-cp', tmp, 'com.android.internal.Trial'], cwd=tmp, check=True, timeout=15)


if __name__ == '__main__':
    main()
