"""Synthetic path checks. No real cache files or Android tools."""
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

cache = runpy.run_path(str(Path(__file__).with_name('cache.py')))


def reject(fn, *args):
    try:
        fn(*args)
    except (ValueError, OSError):
        return
    raise AssertionError('unsafe path accepted')


with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve()
    catalog, holder = root / 'catalog', root / 'holder'
    catalog.mkdir()
    holder.mkdir()
    for name in ('metadata.1.0.sjson', 'build.gradle.kts'):
        (catalog / name).touch()
    row = {'packages': {}}
    for name, count in zip(cache['trial']['NAMES'], (2, 2, 1)):
        version = holder if count == 1 else catalog / name / '1'
        version.mkdir(parents=True, exist_ok=True)
        files = ['base.apk', 'split.apk'][:count]
        row['packages'][name] = dict(version=1, files=files)
        for file in files:
            (version / file).touch()
    (holder / 'gmscompat_config').touch()
    layout = cache['layout']
    layout(catalog, holder, row)
    alias = root / 'alias'
    alias.symlink_to(root, target_is_directory=True)
    reject(cache['directory'], alias / 'catalog')
    reject(cache['directory'], catalog / '..' / 'catalog')
    version = catalog / cache['trial']['NAMES'][0] / '1'
    for path in (catalog, holder, version, version.parent):
        extra = path / 'extra'
        extra.touch()
        reject(layout, catalog, holder, row)
        extra.unlink()
    for path in (catalog / 'metadata.1.0.sjson', holder / 'base.apk',
                 holder / 'gmscompat_config', version / 'split.apk', version):
        saved = root / 'saved'
        path.rename(saved)
        reject(layout, catalog, holder, row)
        path.symlink_to(saved, target_is_directory=saved.is_dir())
        reject(layout, catalog, holder, row)
        path.unlink()
        saved.rename(path)
    layout(catalog, holder, row)
print('PASS synthetic layout and 16 expected path rejections')
