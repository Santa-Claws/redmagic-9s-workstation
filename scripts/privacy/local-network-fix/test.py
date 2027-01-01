"""Replay the pinned baseline and the in-memory DNS candidate. No source output."""
from hashlib import sha256
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "local-network"
TOOLS = runpy.run_path(str(HERE / 'candidate.py'))
once = TOOLS['once']


def pinned(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError('review changed input ' + path.name)
    return data.decode()


def main(tree):
    pinned(BASE / 'test.py', 'a00fae7b67e4f83c61e7d68aa82c8a7ef805ac9b903837497fc1117c3239fd90')
    replay = pinned(BASE / 'Replay.java.in',
                    '03cb6aa6c992f39e22b0ec0070f5c57f7f796eb0bf22a65058e951e010d953dc')
    base = runpy.run_path(str(BASE / 'test.py'))
    base['main'](tree)
    extract = base['extract']
    src = {Path(name).stem: pinned(tree / 'packages/modules/Connectivity' / name, digest)
           for name, digest in base['PINS'].items()}
    pinned(tree / 'packages/modules/Connectivity/service/src/com/android/server/connectivity/NetworkAgentInfo.java',
           '676baf1ec8931b37bbe118947fe3370326b021881752e8be006ccb426c5d68ba')
    service = TOOLS['candidate'](src['ConnectivityService'])
    if sha256(service.encode()).hexdigest() != (
            'b11ee0e8c42ae377eb72155e935b90982127b8ddce8a0488d10c3937e061469c'):
        raise ValueError('review generated ConnectivityService')
    methods = [extract(service, name + '(') for name in (
        'private void updateLocalNetworkAddresses',
        'public static List<IpPrefix> getLocalNetworkPrefixesForAddress',
        'private void addLocalAddressesToBpfMap', 'private void removeLocalAddressesFromBpfMap',
        'private void addLocalDnsesToBpfMap', 'private static void collectLocalDns',
        'private static void collectMatchingDns', 'private void removeObsoleteLocalDns')]
    methods.extend(extract(src['NetworkStackConstants'], 'public static final List<IpPrefix> '
                           + name, ');') for name in ('IPV4_LOCAL_PREFIXES',
                                                      'MULTICAST_AND_BROADCAST_PREFIXES'))
    methods.extend([extract(src['LinkPropertiesUtils'], 'public static class CompareResult<T>'),
                    extract(src['PermissionMonitor'], 'void setLocalNetworkPermissions(')])
    replay = once(replay, '/*SERVICE*/', '\n'.join(methods))
    replay = once(replay, '/*PREFIX*/', '\n'.join(extract(src['IpPrefix'], 'public boolean ' + m
                                                         + '(') for m in ('contains', 'containsPrefix')))
    replay = once(replay, '/*GATE*/', extract(src['PermissionMonitor'],
                  'public boolean shouldEnforceLocalNetRestrictions(', '\n        }'))
    replay = once(replay, '/*CHANGE*/', extract(src['ConnectivityCompatChanges'],
                  'public static final long RESTRICT_LOCAL_NETWORK =', ';'))
    replay = replay.replace('@Nullable ', '').replace('@NonNull ', '')
    replay = once(replay, '''List<InetAddress> getDnsServers) {
        List<String> getAllInterfaceNames() { return List.of(getInterfaceName); }
        List<LinkProperties> getStackedLinks() { return List.of(); }''',
        '''List<InetAddress> getDnsServers, List<LinkProperties> getStackedLinks) {
        LinkProperties(String iface, List<LinkAddress> addresses, List<InetAddress> dns) {
            this(iface, addresses, dns, List.of());
        }
        List<String> getAllInterfaceNames() {
            List<String> names = new ArrayList<>();
            if (getInterfaceName != null) names.add(getInterfaceName);
            for (var stacked : getStackedLinks) names.addAll(stacked.getAllInterfaceNames());
            return names;
        }''')
    replay = once(replay, 'void removeLocalNetAccess(', '''final List<Key> deletes = new ArrayList<>();
        void removeLocalNetAccess(''')
    replay = once(replay, 'rules.remove(new Key(b,i,a,p,n));',
                  'deletes.add(new Key(b,i,a,p,n)); rules.remove(new Key(b,i,a,p,n));')
    replay = once(replay, 'void run() {', (HERE / 'Cases.java.in').read_text() + '\n    void run() {')
    replay = once(replay, 'test(false,"wifi","192.168.20.1",17,53); // stale exact DNS exception',
                  'test(true,"wifi","192.168.20.1",17,53);')
    replay = once(replay, 'check(mBpfNetMaps.rules.size()==3,"stale DNS exception count");',
                  'check(mBpfNetMaps.rules.isEmpty(),"clean DNS disconnect");')
    replay = once(replay, 'System.out.println("PASS "+count+" host checks including stale UID and DNS observations");',
                  'turnover(); System.out.println("PASS "+count+" candidate checks, stale UID remains");')
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / 'Replay.java'
        path.write_text(replay)
        subprocess.run([shutil.which('java') or 'java', '-Xmx96m', '-XX:ActiveProcessorCount=1',
                        '-XX:+UseSerialGC', '-XX:-UsePerfData', '-Djava.io.tmpdir=' + temp,
                        '-cp', temp, str(path)], cwd=temp, env={}, check=True, timeout=30)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: python3 -IB test.py FROZEN_ANDROID_ROOT')
    main(Path(sys.argv[1]).resolve(strict=True))
