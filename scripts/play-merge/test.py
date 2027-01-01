"""Host regressions for the pinned merge and the optional local stage."""
import sys
from pathlib import Path
from stage import check_path, merge
from adapt import adapt, PINS

for path in ('../outside', '.git/config', '/tmp/pkg', 'aa//bb', 'file\nmore'):
    try:
        check_path(path)
    except ValueError:
        continue
    raise AssertionError(path)
for name in PINS:
    try:
        adapt(name, b'unreviewed change')
    except ValueError:
        continue
    raise AssertionError(name)
assert merge(b'A\n', b'B\n', b'C\n')[0] == 'conflict'
assert merge(None, b'A', b'B') == ('structural', None)
assert merge(b'A', b'A', b'B') == ('clean', b'B')
if len(sys.argv) == 2:
    stage = Path(sys.argv[1])
    review = stage/'review'
    assert not (stage/'conflicts').exists()
    files = [f for f in review.rglob('*') if f.is_file()]
    assert len(files) == 347
    assert not any(f.suffix in ('.pk8', '.pem') or f.is_symlink() for f in files)
    def content(name):
        file, = review.rglob(name + '.java')
        return file.read_text()
    assert 'isMicrogSigned' in content('AppsFilterImpl') and '|| isGmsApp' in content('AppsFilterImpl')
    assert 'GRANT_RUNTIME_PERMISSIONS' in content('ExternalStorageProvider')
    assert not list(review.rglob('DownloadProvider.java'))
    loader = content('GmsCompatLib')
    assert loader.index('candidate.isUpdatedSystemApp()') < loader.index('createPackageContext(')
    assert loader.index('info.isUpdatedSystemApp()') < loader.index('getClassLoader()')
    for name in ('info', 'candidate'):
        assert f'!{name}.isSystemApp()' in loader and f'!{name}.enabled' in loader
    assert 'persist.gmscompat_test_pkgs' not in content('GmsCompat')
    assert 'sys.gmscore_grant' not in content('GmsCoreHooks')
    for item in ('registerDevModeReceiver', 'SHELL_UID', 'ROOT_UID'):
        assert item not in content('GosPackageStatePermissions')
    assert not (review/'system/sepolicy').exists()
print('Merge checks passed')
