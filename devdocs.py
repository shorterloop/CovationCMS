"""Run the Mintlify docs on this computer under /docs, behind the CMS.

    python3 devdocs.py [--port 3000]   # builds .docs-local/ and runs `mint dev` on http://localhost:3000

server.py runs this by itself when DOCS_ORIGIN is a local address (http://localhost:3000) and nothing answers
there yet, and stops it when the server stops: `python3 cms/server.py` is then the one command.

`mint dev` serves every page from the root (/quickstart), but the CMS forwards only /docs/* to the docs
(docsproxy.py), so the site can keep /. This copies docs/ into .docs-local/docs/, prefixes every page in
docs.json and every site-root link in the pages with /docs, and runs `mint dev` there: the docs then answer at
/docs/quickstart, exactly as the hosted Mintlify site does with /docs set as its base path. Edit the pages in
docs/ as usual; run this again to pick up a change to docs.json or a new page (mint dev reloads edits to pages
it already has only inside .docs-local/, so rerun after editing).

Needs the Mintlify CLI: npm i -g mint
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / 'docs'
OUT = HERE / '.docs-local'
BASE = 'docs'

LINK = re.compile(r'''(\]\(|href=["']|src=["'])/(?!/|_mintlify/|docs/)''')


def prefix_pages(node):
    if isinstance(node, list):
        return [prefix_pages(x) for x in node]
    if isinstance(node, dict):
        return {k: (prefix_pages(v) if k in ('pages', 'groups', 'tabs', 'anchors', 'dropdowns', 'versions',
                                              'languages', 'menu', 'navigation') else v) for k, v in node.items()}
    if isinstance(node, str) and not node.startswith(('http://', 'https://', '/')):
        return f'{BASE}/{node}'
    return node


def prefix_url(v):
    return f'/{BASE}{v}' if isinstance(v, str) and v.startswith('/') and not v.startswith(f'/{BASE}/') else v


def build():
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(SRC, OUT / BASE, ignore=shutil.ignore_patterns('docs.json', 'node_modules', '.*'))
    for f in (OUT / BASE).rglob('*'):
        if f.suffix in ('.mdx', '.md'):
            f.write_text(LINK.sub(lambda m: f'{m.group(1)}/{BASE}/', f.read_text(encoding='utf-8')), encoding='utf-8')
    conf = json.loads((SRC / 'docs.json').read_text(encoding='utf-8'))
    conf['navigation'] = prefix_pages(conf.get('navigation', {}))
    for k in ('light', 'dark'):
        if isinstance(conf.get('logo'), dict):
            conf['logo'][k] = prefix_url(conf['logo'].get(k))
    conf['favicon'] = prefix_url(conf.get('favicon'))
    primary = (conf.get('navbar') or {}).get('primary') or {}
    if 'href' in primary:
        primary['href'] = prefix_url(primary['href'])
    (OUT / 'docs.json').write_text(json.dumps(conf, indent=2), encoding='utf-8')


if __name__ == '__main__':
    port = sys.argv[sys.argv.index('--port') + 1] if '--port' in sys.argv else '3000'
    build()
    print(f'Built {OUT}. Starting mint dev: the docs answer at http://localhost:{port}/docs', flush=True)
    sys.exit(subprocess.call(['mint', 'dev', '--no-open', '--port', port], cwd=OUT))
