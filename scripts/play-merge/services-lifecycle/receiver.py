# SPDX-License-Identifier: Apache-2.0
"""Offline derivative of only the disabled SDK review endpoint."""
from hashlib import sha256

ORIGINAL = "ace1fd7d61904b09eb1acf0067f4b969a5f9aafcb67cc9afe3a5021e539e20a1"

# Main-thread Service callbacks never wait for a Binder worker. Revocation is
# monotonic per receiver. A newly delivered onBind never reuses the old object.
SERVICE = """    private Receiver bound;
    private boolean destroyed;

    @Override public IBinder onBind(Intent intent) {
        if (destroyed || bound != null) return null;
        bound = new Receiver(getApplicationContext());
        return bound;
    }

    private void retire() {
        if (bound != null) {
            bound.retire();
            bound = null;
        }
    }

    @Override public boolean onUnbind(Intent intent) {
        retire();
        return false;
    }

    @Override public void onDestroy() {
        destroyed = true;
        retire();
        super.onDestroy();
    }"""

OWNER = """        private volatile Context owner;

        private void retire() {
            owner = null;
        }

        private Context current() {
            Context context = owner;
            if (context == null) throw new SecurityException();
            return context;
        }"""


def adapt(raw):
    if sha256(raw).hexdigest() != ORIGINAL:
        raise ValueError("review SDK service change")
    source = raw.decode()
    edits = [
        ("""    @Override public IBinder onBind(Intent intent) {
        return new Receiver(getApplicationContext());
    }""", SERVICE, 1),
        ("        private final Context owner;", OWNER, 1),
        ("SdkIdentity.requireRole(owner,", "SdkIdentity.requireRole(current(),", 4),
        ("Snapshot.read(owner)", "Snapshot.read(current())", 1),
        ("            return value;", """            current();
            return value;""", 1),
        ("            return verified(caller);", """            long value = verified(caller);
            Request.process(caller, pkg, process, lifetime);
            current();
            return value;""", 1),
    ]
    for before, after, count in edits:
        if source.count(before) != count:
            raise ValueError("unexpected service structure")
        source = source.replace(before, after)
    return source.encode()
