"""Offline review of Store source eligibility. No Android bindings or install decisions."""
from dataclasses import dataclass
from enum import Enum, auto
from hashlib import sha256
import json
import re

STORE = 'com.android.vending'
VERSION = 85312740
OLD = 'f0fd6c5b410f25cb25c3b53346c8972fae30f8ee7411df910480ad6b2d60db83'
CURRENT = '7ce83c1b71f3d572fed04c8d40c5cb10ff75e6d87d9df6fbd53f0468c2905053'
FILE_SET = '54ebd48940c795ae0e24e9eb26bcfc21feb08aaeadb462129265ed0413b269e2'


def inventory(files):
    """Fingerprint sorted reviewed (catalog filename, size, SHA-256) triples."""
    if type(files) is not tuple or len(files) != 7:
        raise ValueError('Unexpected number of APKs')
    names = set()
    for item in files:
        if type(item) is not tuple or len(item) != 3:
            raise ValueError('Unexpected entry')
        name, size, digest = item
        if (type(name) is not str or not re.fullmatch(r'[a-zA-Z0-9_.]{1,128}\.apk', name)
                or name in names or type(size) is not int or not 0 < size < 2**63
                or type(digest) is not str or not re.fullmatch('[0-9a-f]{64}', digest)):
            raise ValueError('Invalid APK metadata')
        names.add(name)
    return sha256(json.dumps(sorted(files), separators=(',', ':')).encode()).hexdigest()


@dataclass(frozen=True)
class Evidence:
    # Synthetic observations supplied by tests. No actual cryptographic verification here.
    package: str
    version: int
    current: tuple
    history: tuple
    file_set: str
    uid: int
    users: tuple
    private_ordinary: bool
    reconciled_and_committed: bool
    owner_unlocked: bool
    fresh_apk_verification: bool

    def matches(self):
        return (self.package == STORE and type(self.version) is int and self.version == VERSION
                and self.current == (CURRENT,) and self.history == (OLD, CURRENT)
                and self.file_set == FILE_SET and type(self.uid) is int and 10000 <= self.uid <= 19999
                and self.users == (0,) and type(self.users[0]) is int
                and self.private_ordinary is True and self.reconciled_and_committed is True
                and self.owner_unlocked is True and self.fresh_apk_verification is True)


class Stage(Enum):
    INVALID = auto()
    WAIT_EVIDENCE = auto()
    WAIT_OWNER = auto()
    BLOCKED_MISSING_REQUEST = auto()


class Review:
    """Every boundary discards earlier review. No stage authorizes anything."""

    def __init__(self):
        self.invalidate()

    def invalidate(self):
        self._epoch = None
        self._snapshot = None
        self._stage = Stage.INVALID

    def begin(self, event):
        self.invalidate()
        if event not in ('install', 'replace', 'boot'):
            return None
        self._epoch = object()  # In-memory event marker, never a credential.
        self._stage = Stage.WAIT_EVIDENCE
        return self._epoch

    def observe(self, epoch, evidence):
        if (epoch is None or epoch is not self._epoch or type(evidence) is not Evidence
                or not evidence.matches() or
                (self._snapshot is not None and self._snapshot != evidence)):
            self.invalidate()
        elif self._stage is Stage.WAIT_EVIDENCE:
            self._snapshot = evidence
            self._stage = Stage.WAIT_OWNER
        return self._stage

    def choose(self, epoch, evidence, opt_in):
        # A choice cannot double as the initial verification event.
        if (self._stage is not Stage.WAIT_OWNER or opt_in is not True
                or self.observe(epoch, evidence) is not Stage.WAIT_OWNER):
            self.invalidate()
        else:
            # This exact signed release lacks the ordinary declaration.
            self._stage = Stage.BLOCKED_MISSING_REQUEST
        return self._stage
