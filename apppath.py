"""Where the admin app lives on the CMS's own address: /admin, unless cms-config.py says otherwise.

    ADMIN_PATH = '/cms'        in cms-config.py (or CMS_ADMIN_PATH in the environment)

The code is written with /admin throughout (the server, the features, the admin's own scripts). The path is changed
only at the edges, here: a request under the chosen path is answered as /admin; the admin's scripts, pages and styles,
redirects, links in API answers and links in emails go out with the chosen path. Records keep /admin (a notification's
link, for example), so changing the path later never leaves stale links behind. With the default, nothing is changed.
"""
import os
import re

BUILTIN = '/admin'
# Paths the site or the CMS already answer: the admin cannot take them.
RESERVED = {'/api', '/preview', '/theme-preview', '/staging', '/env', '/media', '/fonts'}


def _chosen():
    raw = (os.environ.get('CMS_ADMIN_PATH') or BUILTIN).strip()
    path = '/' + raw.strip('/')
    if not re.fullmatch(r'/[A-Za-z0-9][A-Za-z0-9_-]{0,63}', path) or path.lower() in RESERVED:
        raise SystemExit(f'ADMIN_PATH {raw!r} cannot be used. Use one word of letters, numbers, - or _, '
                         f'such as /admin or /cms, and not {", ".join(sorted(RESERVED))}.')
    return path


APP = _chosen()
MOVED = APP != BUILTIN
# '/harbor' when other sites answer at the same address (ee/sites), else ''. Then nothing outside APP is ours: the public
# endpoints are handed out below it (/harbor/_forms/submit), and the website itself is never shown at that address.
MOUNT = APP if os.environ.get('CMS_SHARED_ADDRESS') == '1' else ''
_FOUND = '/.well-known/'


def below(address, ours):
    """The address that answers our public endpoints: with MOUNT behind it when it is the one we share (ours: the CMS's own)."""
    host = lambda u: re.sub(r'^https?://', '', (u or '').strip().lower()).rstrip('/')
    return address + MOUNT if MOUNT and address and host(address) == host(ours) else address


def public_path(path):
    """/harbor/_forms/submit -> /_forms/submit, as the features know it. Also /.well-known/<name>/harbor…, where apps look for
    what a server at /harbor says about itself. Anything else is returned as it is."""
    if path.startswith((APP + '/_', APP + _FOUND)):
        return path[len(APP):]
    if MOUNT and path.startswith(_FOUND):
        name, _, rest = path[len(_FOUND):].partition('/')
        if ('/' + rest + '/').startswith(MOUNT + '/'):
            return _FOUND + name + ('/' + rest)[len(MOUNT):]
    return path

# /admin as a path in the admin's own files: in strings, URLs and regular expressions (\/admin\/). Not after a
# letter, digit, dot or dash, so words such as "example.com/admin" in help text and "sysadmin/" are left alone.
_IN_TEXT = re.compile(r'(?<![A-Za-z0-9_.-])/admin(?=[/\\\'"`#?()$\s]|$)')
# 'admin/preview/' written without its slash inside a regular expression (blog/convert.js)
_IN_PATTERN = re.compile(r'(?<=\|)admin/(?=preview/)')


def url(s):
    """'/admin…' as the code writes it -> the address people use. Anything else is returned as it is."""
    if MOVED and isinstance(s, str) and (s == BUILTIN or s.startswith((BUILTIN + '/', BUILTIN + '?', BUILTIN + '#'))):
        return APP + s[len(BUILTIN):]
    return s


def internal(s):
    """The reverse of url(): an admin address as the browser has it ('/cms/…') -> as the code writes it ('/admin/…')."""
    if MOVED and isinstance(s, str) and (s == APP or s.startswith((APP + '/', APP + '?', APP + '#'))):
        return BUILTIN + s[len(APP):]
    return s


def is_app(path):
    """The path belongs to the admin app, under either name: never a page of the website, never crawled."""
    return any(path == p or path.startswith((p + '/', p + '?')) for p in {BUILTIN, APP})


def text(t):
    """The admin's own script, page or stylesheet, with /admin replaced by the chosen path."""
    if not MOVED:
        return t
    return _IN_PATTERN.sub(APP[1:] + '/', _IN_TEXT.sub(APP, t))


def data(v):
    """An API answer: every string that is an admin address ('/admin/…') gets the chosen path."""
    if not MOVED:
        return v
    if isinstance(v, str):
        return url(v)
    if isinstance(v, dict):
        return {k: data(x) for k, x in v.items()}
    if isinstance(v, list):
        return [data(x) for x in v]
    return v


_NAMES = '|'.join(re.escape(p.strip('/')) for p in sorted({BUILTIN, APP}))
# Draft-file addresses as the editor shows them (/admin/preview/…, /<chosen path>/preview/…, the older /preview/…),
# for turning back into the site's own addresses: re.sub(PREVIEW_IN_HTML, r'\1/', html). Group 1 is what came before.
PREVIEW_IN_HTML = re.compile(r'''(["'(=]\s*)/(?:(?:''' + _NAMES + r''')/)?preview/''')
PREVIEW_PREFIXES = tuple(sorted({BUILTIN + '/preview/', APP + '/preview/'})) + ('/preview/',)
