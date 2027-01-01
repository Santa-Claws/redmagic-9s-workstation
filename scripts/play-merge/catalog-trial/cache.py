"""Opt-in local audit. Never stage, execute or install APKs."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import runpy
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory

trial = runpy.run_path(str(Path(__file__).with_name('trial.py')))
require = trial['require']


def directory(path):
    # Keep the original path until each ancestor has been checked.
    require('..' not in path.parts, 'parent traversal')
    path = path.absolute()
    for part in (*reversed(path.parents), path):
        require(stat.S_ISDIR(part.lstat().st_mode), 'bad directory')
    return path


def members(path, expected, folders=()):
    expected, folders = set(expected), set(folders)
    require({item.name for item in path.iterdir()} == expected | folders, 'unexpected contents')
    for name in expected:
        require(stat.S_ISREG((path / name).lstat().st_mode), 'bad file')
    for name in folders:
        require(stat.S_ISDIR((path / name).lstat().st_mode), 'bad directory')


def layout(catalog, holder, row):
    core, store, config = trial['NAMES']
    members(catalog, ('metadata.1.0.sjson', 'build.gradle.kts'), (core, store))
    for name in (core, store):
        package = row['packages'][name]
        version = str(package['version'])
        members(catalog / name, (), (version,))
        members(catalog / name / version, package['files'])
    members(holder, (*row['packages'][config]['files'], 'gmscompat_config'))


def audit(catalog, holder, frozen, tools):
    catalog, holder = directory(catalog), directory(holder)
    members(catalog, ('metadata.1.0.sjson', 'build.gradle.kts'), trial['NAMES'][:2])
    with redirect_stdout(StringIO()):
        row, packages = trial['authenticated_inputs'](catalog, trial['index']['FIRST_TIME'])
        layout(catalog, holder, row)
        for name in trial['NAMES'][:2]:
            trial['review']['audit'](catalog, tools, name, packages[name])
    # The existing holder verifier writes a temporary holder.apk in its working directory.
    with TemporaryDirectory() as work:
        subprocess.run([sys.executable, '-IB', trial['ROOT'] / 'config-candidate/check.py',
                        catalog, holder, frozen / 'prebuilts/sdk/tools/linux',
                        frozen / 'prebuilts/jdk/jdk25/linux-x86/bin'], cwd=work,
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=90)
    layout(catalog, holder, row)
    return trial['assess'](row, tuple(v - 1 for v in trial['VERSIONS']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('catalog', 'holder', 'frozen', 'tools'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        decision = audit(args.catalog, args.holder, args.frozen.resolve(), args.tools.resolve())
        require(decision.startswith('BLOCKED'), 'unexpected policy')
    except Exception:
        sys.exit('FAIL closed. Check trusted tools, cache layout, metadata and APK verification.')
    print('PASS 20 local APK checks. Synthetic prior.', decision)
