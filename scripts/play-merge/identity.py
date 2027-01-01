"""Run from compile.sh after validating the complete review tree. Trusted inputs only."""
from pathlib import Path
import subprocess
import sys

base = Path('frameworks/base')
app = base/'core/java/android'
ids = (app/'ext/PackageId.java').read_text()
parser = (base/'services/core/java/com/android/server/pm/ext/PackageExtInit.java').read_text()
compat = (app/'app/compat/gms/GmsCompat.java').read_text()


def method(signature):
    start = compat.index(signature)
    end = compat.index('\n    }', start)
    return compat[start:end] + '\n    }\n'


dest = Path(sys.argv[1])
(dest/'PackageId.java').write_text(ids[ids.index('public interface PackageId'):])
template = Path(__file__).with_name('Identity.java.in').read_text()
body = parser[parser.index('private int getPackageId()'):parser.rindex('}')]
body += method('public static boolean isEnabledFor(int')
body += method('private static boolean isTestPackage(String packageName)')
body += method('public static boolean isDevBuild()')
(dest/'Identity.java').write_text(template.replace('// PORT_METHODS', body))
subprocess.run(['javac', '-proc:none', 'PackageId.java', 'Identity.java'], cwd=dest, check=True)
subprocess.run(['java', '-ea', '-cp', '.', 'Identity'], cwd=dest, check=True)
