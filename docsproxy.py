"""Serve a Mintlify docs site from this server's address, at /docs, as Mintlify's reverse-proxy guide asks.

DOCS_ORIGIN in cms-config.py (or CMS_DOCS_ORIGIN): the docs site, https://<your-subdomain>.mintlify.site.
DOCS_PATH (or CMS_DOCS_PATH): where the docs live here, /docs unless set; it must match the base path set in the
Mintlify dashboard (Settings > Custom domain: <this host>/docs). Then, on the CMS's own host (never on the published
site's custom domain):

    /                          redirects to /docs
    /docs, /docs/*             forwarded, every method
    /_mintlify/*               forwarded from the root (API, analytics, search; POST too)
    /mintlify-assets/*         forwarded from the root
    /.well-known/vercel/*      forwarded

The Host header is not forwarded: the request goes to the Mintlify host with Origin set to it. X-Forwarded-For,
X-Forwarded-Proto, X-Real-IP and User-Agent are. Responses come back as they are, cache headers included;
redirects to the Mintlify host are turned into paths on this one.
"""
import atexit
import http.client
import os
import shutil
import signal
import socket
import subprocess
import sys
import re
import urllib.parse

import clientip

ROOT_PREFIXES = ('/_mintlify/', '/mintlify-assets/', '/favicons/', '/.well-known/vercel/')
HOP = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'te', 'trailer', 'transfer-encoding',
       'upgrade', 'host', 'content-length', 'origin', 'x-forwarded-for', 'x-forwarded-proto', 'x-forwarded-host',
       'x-real-ip', 'cookie'}
PATH = re.compile(r'^/[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
MAX_BODY = 10 << 20


def _local(host):
    return host in ('localhost', '127.0.0.1', '::1') or host.endswith(('.internal', '.local'))


def _settings():
    raw = os.environ.get('CMS_DOCS_ORIGIN', '').strip().rstrip('/')
    if not raw:
        return None, ''
    u = urllib.parse.urlparse(raw)
    if not u.hostname or u.path not in ('', '/') or not (u.scheme == 'https' or u.scheme == 'http' and _local(u.hostname)):
        raise SystemExit(f'DOCS_ORIGIN must be the docs site\'s address, such as https://your-docs.mintlify.site (got {raw!r})')
    base = os.environ.get('CMS_DOCS_PATH', '').strip().rstrip('/') or '/docs'
    if not PATH.match(base):
        raise SystemExit(f'DOCS_PATH must be one word after a slash, such as /docs (got {base!r})')
    return u, base


ORIGIN, BASE = _settings()


def check_clash(app_path, reserved):
    if ORIGIN and (BASE == app_path or BASE in reserved):
        raise SystemExit(f'DOCS_PATH {BASE} is already the admin\'s or the CMS\'s own path. Choose another, such as /help.')


def handles(path):
    return bool(ORIGIN) and (path == BASE or path.startswith(BASE + '/') or path.startswith(ROOT_PREFIXES))


def home_redirect(path):
    """Where / goes: the docs, when they are set up (server.py keeps / for a published home page instead)."""
    return BASE if ORIGIN and path == '/' else None


def _location(value):
    u = urllib.parse.urlparse(value)
    if u.hostname and u.hostname == ORIGIN.hostname:
        return urllib.parse.urlunparse(('', '', u.path or '/', u.params, u.query, u.fragment))
    return value


def forward(handler):
    """Send handler's request to the docs site and its answer back."""
    method = handler.command
    n = int(handler.headers.get('Content-Length') or 0)
    if n > MAX_BODY:
        return _fail(handler, 413, 'Too large')
    body = handler.rfile.read(n) if n else None
    headers = {k: v for k, v in handler.headers.items() if k.lower() not in HOP}
    if handler.headers.get('Cookie'):
        headers['Cookie'] = '; '.join(c.strip() for c in handler.headers['Cookie'].split(';')
                                      if not c.strip().startswith(('cms_', '__Host-cms_')))      # never the CMS's own session
    peer = handler.client_address[0]
    fwd = handler.headers.get('X-Forwarded-For')
    headers['X-Forwarded-For'] = f'{fwd}, {peer}' if fwd else peer
    headers['X-Forwarded-Proto'] = handler.headers.get('X-Forwarded-Proto') or 'http'
    headers['X-Real-IP'] = clientip.visitor(handler)
    headers['Origin'] = ORIGIN.hostname
    headers['Host'] = ORIGIN.netloc
    if body is not None:
        headers['Content-Length'] = str(len(body))
    conn_cls = http.client.HTTPSConnection if ORIGIN.scheme == 'https' else http.client.HTTPConnection
    conn = conn_cls(ORIGIN.hostname, ORIGIN.port, timeout=30)
    try:
        conn.request(method, handler.path, body=body, headers=headers)
        r = conn.getresponse()
        data = r.read()
    except (OSError, http.client.HTTPException) as e:
        hint = (' Start them with <code>python3 cms/devdocs.py</code> (it serves the docs at '
                f'{ORIGIN.geturl()}), then reload this page.') if _local(ORIGIN.hostname) else ''
        return _fail(handler, 502, f'The docs could not be reached ({e.__class__.__name__}).{hint}')
    finally:
        conn.close()
    handler.send_response(r.status, r.reason)
    for k, v in r.getheaders():
        lk = k.lower()
        if lk in HOP:
            continue
        v = _location(v) if lk == 'location' else v
        # a header folded over two lines arrives with its line break: ours go out on one line
        handler.send_header(k.replace('\r', '').replace('\n', ''), v.replace('\r', '').replace('\n', ''))
    handler.send_header('Content-Length', str(len(data)))
    handler.end_headers()
    if method != 'HEAD':
        handler.wfile.write(data)


def _fail(handler, code, message):
    data = f'<!doctype html><meta charset="utf-8"><title>Docs</title><p style="font:16px system-ui;margin:3em">{message}</p>'.encode()
    handler.send_response(code)
    handler.send_header('Content-Type', 'text/html; charset=utf-8')
    handler.send_header('Content-Length', str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


def start_local(cms_dir, log_dir):
    """With DOCS_ORIGIN on this computer (http://localhost:3000) and nothing answering there, run devdocs.py
    (mint dev) on that port for as long as the server runs, so python3 cms/server.py starts everything."""
    if not ORIGIN or not _local(ORIGIN.hostname):
        return None
    port = ORIGIN.port or 80
    try:
        socket.create_connection((ORIGIN.hostname, port), timeout=0.5).close()
        return None                                     # already running (devdocs.py started by hand)
    except OSError:
        pass
    script = cms_dir / 'devdocs.py'
    if not script.is_file() or not (cms_dir / 'docs' / 'docs.json').is_file():
        return None
    if not shutil.which('mint'):
        print('Docs: DOCS_ORIGIN is local, but the Mintlify CLI is missing. Install it with: npm i -g mint')
        return None
    log_dir.mkdir(parents=True, exist_ok=True)
    log = open(log_dir / 'devdocs.log', 'ab')            # mint dev's own output
    proc = subprocess.Popen([sys.executable, str(script), '--port', str(port)], cwd=cms_dir, stdout=log,
                            stderr=subprocess.STDOUT, start_new_session=True)

    def stop():
        try:
            os.killpg(proc.pid, 15)                     # devdocs.py and the mint dev it started
        except (OSError, AttributeError):
            proc.terminate()
    atexit.register(stop)
    try:                                                # a kill (not only Ctrl+C) stops the docs too
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    except ValueError:
        pass
    print(f'Starting the docs (mint dev on port {port}); they are ready in about 20 seconds.')
    return proc
