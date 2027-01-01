"""Rebuild the disabled framework after removing compatibility log payloads. Offline only."""
from hashlib import sha256
import os
from pathlib import Path
from runpy import run_path
import sys

helper = Path(__file__).resolve().parents[1] / 'services-boot-art/test.py'
if sha256(helper.read_bytes()).hexdigest() != '8b643f49503e3075e3db85ccc1eb41bf8cee7355adc42af4078029105a2d1e47':
    raise ValueError('review ART helper')
art = run_path(str(helper))
hidden = art['h']
dex = hidden['dex']
boot = dex['boot']
graph, check, pinned = (dex[k] for k in ('graph', 'check', 'pinned'))
PROFILE = {
    'source': hidden['helper']('services-privacy/stage.py',
                               '52457f75c8b5293c188bb70e97304e9adb958bd2a6bb2e09b3f9ba20db61347e'),
    'javac': 'af63459d934aa9c751f8c6cc375b80ff1b5df03457339b80366d6285b675bef4',
    'combined/framework.jar': '1faa506942b388cb012dfbd19ebcd7db09764b4b3c896d5a05b90e6695934377',
    'jarjar/framework.jar': 'd682d90bf5672ac64992725056d8968aca30d01b4cd22adcaccb8374812a6d38',
    'jar': 'ef5407e66c8b2419223f7c53318e681d5d65b78997c792f143beea67211325b6',
    'dex': '3057be8c85fe4d17cf2fdb7c36125e3f3c8c64288bfcf0e6c2e3d451e1676e1b',
    'aligned': '8f3f3b4fa2499a357e6f4c7f1228121c43d0f27491838414903bf901cd914dc7',
    'stubs': 'ca93744098cbb4a3415db7adcfbb657ded6537166cc0d4024e00c0a7dbfd32d5',
    'flags': 'c8f986a57f3d9ed2220b09d9b2bae0aba1b8fb60220dfb6ae0acc8585d484465',
    'raw': '7feb7b3369dddf254fd3f389379a2210aba6ff15d1ff466e5152a7b48867fd5c',
    'final': 'abeba623260c814b849cbaa501829830f3a8c0894890799662d5aae26655e0c6',
    'dexset': '3e67481c2ce99ddf5997d8258701780329f9f0b9f4e0f9430ac5aa3de6c32af5',
    'total': 1328, 'blocked': 1194,
    'inputs': '9d9576f5914bb347fb7204ea0e75e4b315e4c5806fe2e46c6e7a7719b9882f8c',
    'profile': 'dc642405b639a812c8d45d25ea48871a9fe190a0ad73fa86b01f99f1554f92b4',
    'boot': '29ff1c86f721488404b37d856c13d37f3c6281cf52efbd669b48edf23d7d136d',
    'mainline': '7d97d8e1d9e2a95f107ff61e44431b5e97950a9756721f247e0a33a67c177edc',
}
REMOVED = b'Lcom/android/internal/gmscompat/GmcPrivSettingsHooks;->-$$Nest$sfgetTAG()Ljava/lang/String;,blocked\n'


def only_removed(old, new):
    skipped, kept = 0, 0
    for line in old:
        if line == REMOVED:
            skipped += 1
        elif next(new, None) == line:
            kept += 1
        else:
            return None
    return kept if skipped == 1 and next(new, None) is None else None


def controls():
    a, b = b'first,blocked\n', b'last,blocked\n'
    check(only_removed([a, REMOVED, b], iter([a, b])) == 2, 'comparison control')
    for original, trial in (([a, b], [a, b]), ([REMOVED, REMOVED], []),
                            ([a, REMOVED, b], [a, b'last,public-api\n']),
                            ([a, REMOVED, b], [a]), ([a, REMOVED], [a, b]),
                            ([a, REMOVED, b], [b, a])):
        check(only_removed(original, iter(trial)) is None, 'bad policy accepted')


def main(lab, source, java_ref, dex_ref, policy_ref):
    controls()
    for directory, kind in [(java_ref, 'boot'), (dex_ref, 'boot-dex'), (policy_ref, 'boot-hidden')]:
        check(directory.parent == lab / 'companion-lab' / ('services-' + kind), 'reference path')
        graph['private'](directory)
    before = pinned(java_ref, 'framework.jar', dex['CANDIDATE'])
    original = pinned(dex_ref, 'framework.jar', '7840289de2a2efa89fea84eb75d09ea804614ea6ffb13a433ce1302ab99e3bce')
    pinned(policy_ref, 'framework.jar', '4e4c66686ab1efdfdec93bbc973daa5e5d4f2a9f87bbc5989eff9872583618f0')
    flags = pinned(policy_ref, 'flags', 'e84c59bc8a773d6f6d6aaa0519e2b8e8e9a617ccd61cc07855640d53374c438a')

    java_run = boot['main'](lab, source, PROFILE)
    after = pinned(java_run, 'framework.jar', PROFILE['jar'])
    old, new = map(boot['jar_contents'], [before, after])
    check(old.keys() == new.keys(), 'implementation payload names changed')
    changed = sorted(k for k in old if old[k] != new[k])
    check(len(changed) == 34 and sha256('\n'.join(changed).encode()).hexdigest() ==
          '6a227532cc0c1bc6b9c6dfffd8a5c545d2604bcbd8bc098b21c5e21154cbba21', 'implementation delta')
    print('34 changed class files, no new payload names')

    dex_run = dex['main'](lab, java_run, PROFILE)
    result = pinned(dex_run, 'framework.jar', PROFILE['dex'])
    check(dex['inventory'](original) == dex['inventory'](result), 'DEX class or resource drift')
    policy_run = hidden['main'](lab, java_run, dex_run, PROFILE)
    policy = pinned(policy_run, 'flags', PROFILE['flags'])
    with flags.open('rb') as old_flags, policy.open('rb') as new_flags:
        check(only_removed(old_flags, new_flags) == 744884, 'expected exactly one removed log accessor')
    print('744884 retained policy lines identical, sole removal is the blocked TAG accessor')
    art_run = art['main'](lab, policy_run, PROFILE)
    print('private redacted runs', *(d.name for d in (java_run, dex_run, policy_run, art_run)))


if __name__ == '__main__':
    if len(sys.argv) != 6:
        sys.exit('test.py OWNER_LAB SOURCE_RUN BOOT_CONTROL DEX_CONTROL HIDDEN_CONTROL')
    os.umask(0o077)
    main(*(graph['path'](v) for v in sys.argv[1:]))
