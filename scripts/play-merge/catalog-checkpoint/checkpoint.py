"""Linux host. Persist signed catalog evidence only. No package or release decision."""
import argparse
from contextlib import contextmanager, redirect_stdout
import fcntl
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import runpy
import stat
import tempfile

index = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'play-index.py'))
require = index['require']
LIMIT = 4 * 1024**2
FILE = 'catalog.sjson'


def authenticated(source, data, floor):
    # Keep the verifier's independent host-clock ceiling as well as our policy.
    with redirect_stdout(StringIO()):
        packages = index['verified'](source, data, floor)
    require(isinstance(packages, dict), 'Invalid packages')
    return json.loads(data.split(b'\n', 1)[0])['time'], sha256(data).hexdigest()


@contextmanager
def directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        yield fd
    finally:
        os.close(fd)


def previous(fd):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(FILE, flags, dir_fd=fd), 'rb') as stream:
        s = os.fstat(stream.fileno())
        require(stat.S_ISREG(s.st_mode) and s.st_uid == os.geteuid() and
                stat.S_IMODE(s.st_mode) == 0o600 and s.st_nlink == 1, 'Unsafe checkpoint')
        data = stream.read(LIMIT + 1)
        require(len(data) <= LIMIT, 'Oversized checkpoint')
        return data


def persist(path, fd, data):
    tmp, name = tempfile.mkstemp(dir=path)
    try:
        with os.fdopen(tmp, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path / FILE)
        os.fsync(fd)
    finally:
        Path(name).unlink(missing_ok=True)


def record(state, source, data, *, now, max_age, bootstrap=False):
    """State is a dedicated directory in a trusted parent. Never recover implicitly."""
    require(type(now) is int and type(max_age) is int and max_age > 0 and
            type(bootstrap) is bool and len(data) <= LIMIT, 'Invalid policy or input')
    state = state.absolute()
    if bootstrap:
        # Do not leave a fresh-looking directory after rejecting the initial input.
        stamp, _ = authenticated(source, data, index['FIRST_TIME'])
        require(0 <= now - stamp <= max_age, 'Outside freshness policy')
        state.mkdir(mode=0o700)
        with directory(state.parent) as parent:
            os.fsync(parent)
    with directory(state) as fd:
        s = os.fstat(fd)
        require(s.st_uid == os.geteuid() and stat.S_IMODE(s.st_mode) == 0o700, 'Unsafe directory')
        fcntl.flock(fd, fcntl.LOCK_EX)
        if bootstrap:
            require(not os.listdir(fd), 'Expected empty new directory')
            floor, digest = index['FIRST_TIME'], index['FIRST_SHA256']
        else:
            floor, digest = authenticated(source, previous(fd), index['FIRST_TIME'])
        stamp, candidate = authenticated(source, data, floor)
        require(stamp > floor or (stamp == floor and candidate == digest), 'Replay or conflict')
        require(0 <= now - stamp <= max_age, 'Outside freshness policy')
        if bootstrap or stamp > floor:
            persist(state, fd, data)
        else:
            os.fsync(fd)  # Also complete a previous interrupted post-rename sync.
        return stamp, candidate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('catalog', type=Path)
    parser.add_argument('state', type=Path)
    parser.add_argument('--now', type=int, required=True, help='Trusted review time, Unix seconds')
    parser.add_argument('--max-age', type=int, required=True, help='Maximum age in seconds')
    parser.add_argument('--bootstrap', action='store_true', help='New trust history only')
    args = parser.parse_args()
    try:
        result = record(args.state, index['read'](args.catalog / 'build.gradle.kts', 128 * 1024),
                        index['read'](args.catalog / 'metadata.1.0.sjson', LIMIT),
                        now=args.now, max_age=args.max_age, bootstrap=args.bootstrap)
    except Exception:
        parser.exit(1, 'Checkpoint unavailable or rejected. Review history. No install authorization.\n')
    print('Signed catalog checkpoint', *result, 'No install authorization.')


if __name__ == '__main__':
    main()
