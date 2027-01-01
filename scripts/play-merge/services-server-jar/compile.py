"""Regenerate services.core inputs with the redacted framework header."""
from hashlib import sha256
import json
from pathlib import Path
from runpy import run_path

src = Path(__file__).resolve().parents[1] / 'services-graph/test.py'
if sha256(src.read_bytes()).hexdigest() != '9f7344ce01788490e24e1f5a6c11913335b2e394aecff2fe55ce53dcd387721c':
    raise ValueError('review services-graph')
g = run_path(str(src))
check, pinned, graph, digest = [g[k] for k in ('check', 'pinned', 'graph', 'digest')]
REDACTED = 'cf48ed43889dbb0d5d195996b36fe684347acad4265a3bb2cd2e1605ed43e0f0'


def regenerate(work, frozen, out, java, env, redacted, original):
    tree = redacted / 'tree'
    g['source']['verify'](tree, 156, REDACTED)
    inventory = json.loads(pinned(redacted, 'inventory.json',
        '98a70a3135f710275dfbdeb3fc7899c0c42aaaa14b527f64a036ee874d4772bb').read_text())
    check(inventory.keys() == original.keys(), 'overlay paths')
    changed = [k for k in inventory if inventory[k] != original[k]]
    check(changed and all(k.startswith(g['source']['CORE']) for k in changed), 'unexpected services changes')
    for k, (prior, after) in inventory.items():
        check(prior == original[k][0] and digest(tree / k) == after, 'overlay contents')
    print('Redacted framework files', len(changed), 'service files unchanged')
    merge, cp, *other = g['inputs'](frozen, out)
    g['candidate'](frozen, out, tree, inventory, work, env)
    dst = work / 'candidate'
    dst.mkdir()
    g['framework'](frozen, out, dst, env, java, merge, cp, True)
    g['budget'](work)
    g['compile_module'](frozen, out, tree, dst, env, java, cp, *other, True)
    root = dst / 'classes'
    signature = sha256()
    for p in sorted(root.rglob('*.class'), key=lambda f: str(f.relative_to(root))):
        signature.update(f'{p.relative_to(root)}={digest(p)}\n'.encode())
    check(signature.hexdigest() == '870b097e49dbd6d7cc8bae03962dffbeb1223eabed54a8ee2427789bc448b16a',
          'candidate service bytecode drift')
    g['source']['verify'](tree, 156, REDACTED)
