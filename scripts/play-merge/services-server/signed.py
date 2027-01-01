"""Separate interpreter for legacy imports. Read two method fragments from the compiler replay."""
from pathlib import Path
from hashlib import sha256
import runpy
import sys

here = Path(__file__).resolve().parent
state = here.parent / 'sdk-bound-state'
entry = state / 'test.py'
if sha256(entry.read_bytes()).hexdigest() != '8ebf9de7dbe271cad23ea749539715a7e30e991127d5da910648484d6e5f863d':
    raise ValueError('review bind harness')
trial = runpy.run_path(str(entry))
check, pinned = trial['require'], trial['verify']


def signed(lab, work, selector):
    pinned(state / 'BoundStateTest.java.in', 'f741d16d2c3863525084290bd8c2178b46ce3b8e10ed0e88ea4995b8d80764fc')

    def extend(frozen, stock, root, env, template, identity):
        # Execute the same methods on real parser output without loading system-server hooks.
        tests = """
    static final class PackageId { static final String GMS_CORE_NAME = "com.google.android.gms"; }
    static final class GmsHooks {
        """ + selector + """
    }
    """ + PREVIEW + """
    @Test public void projectionLayoutOnly() throws Exception {
        Fixture c = new Fixture(CORE);
        String expected = MERGED ? CORE : CORE + ".persistent";
        assertEquals(expected, previewProjectionProcess(c.parsed));
        assertNull(previewProjectionProcess(null));
        assertNull(previewProjectionProcess(new Fixture(STORE).parsed));
        var perms = c.parsed.getRequestedPermissions();
        assertTrue(perms.contains("android.permission.FOREGROUND_SERVICE"));
        assertTrue(perms.contains("android.permission.FOREGROUND_SERVICE_MEDIA_PROJECTION"));
        assertTrue(perms.contains("android.permission.FOREGROUND_SERVICE_SYSTEM_EXEMPTED"));
        assertFalse(perms.contains("android.permission.FOREGROUND_SERVICE_SPECIAL_USE"));
        var services = c.parsed.getServices();
        assertFalse(services.stream().anyMatch(s -> s.getName().startsWith("com.android.internal.gmscompat.")));
        var cast = services.stream().filter(s -> (s.getForegroundServiceType()
                & android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION) != 0).toList();
        assertEquals(1, cast.size());
        var remote = cast.get(0);
        assertEquals(CORE + ".cast.media.CastRemoteDisplayProviderService_Persistent", remote.getName());
        assertEquals("android.permission.BIND_REMOTE_DISPLAY", remote.getPermission());
        assertTrue(remote.isExported());
        assertEquals(expected, remote.getProcessName());
        // Even a matching process cannot make a retained shared UID eligible.
        c.state.setSharedUserAppId(c.uid);
        assertEquals(expected, previewProjectionProcess(c.parsed));
        assertFalse(OwnerSnapshot.matches(c.uid, expected, c.peers, c.bound, c.loaded, c.query()));
    }
"""
        check(template.rstrip().endswith('\n}'), 'test fixture')
        return template.rstrip()[:-1] + tests + '}\n'

    replay = trial['trial']
    for generation in (1009, 1011):
        replay(lab / 'frozen', (lab.parent / 'sources/lineage-23.2/out').resolve(strict=True),
               work / 'joint7/overlay/tree', lab / 'play-catalog', work / 'android16-host/input',
               work / 'services-server', server=extend, companion=generation)


if __name__ == '__main__':
    import json
    lab = Path(sys.argv[1])
    snippets = sys.stdin.buffer.read(4096)
    check(sha256(snippets).hexdigest() == '5845f7c7e0c3c34b69c455e665b8064b1911b10a3ed8ccec1b2aedb9ce0eb640',
          'unrecognized decision fragments')
    PREVIEW, selector = json.loads(snippets)
    signed(lab, lab / 'companion-lab', selector)
