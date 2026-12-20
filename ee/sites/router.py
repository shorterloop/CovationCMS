"""Hands a request to the site it is for, as it came: any method, any size, the answer streamed back while it arrives."""
import html
import http.client
import os
import re
import sys

import clientip

CHUNK = 64 * 1024
HOP = {'connection', 'keep-alive', 'proxy-connection', 'proxy-authenticate', 'proxy-authorization', 'te', 'trailer', 'transfer-encoding', 'upgrade'}
# Said again by us, so a visitor cannot claim another address or pretend to be on HTTPS; the last is ours alone.
OURS = {'host', 'content-length', 'x-forwarded-for', 'x-forwarded-proto', 'x-forwarded-host', 'x-real-ip', 'forwarded', 'via', 'x-cms-panel'}


def behind_proxy(h):
    """The request came through a proxy we trust: one on this computer, or CMS_TRUST_PROXY says there is one."""
    return bool(clientip.hops()) or h.client_address[0] in clientip.LOCAL


def scheme(h):
    return 'https' if behind_proxy(h) and (h.headers.get('X-Forwarded-Proto') or '').split(',')[0].strip() == 'https' else 'http'


def body_length(h):
    """The size of the request's body. A body of unknown size, or with two sizes, is refused: servers disagree about where
    such a request ends, which lets one visitor's bytes land in another's request."""
    sizes = h.headers.get_all('Content-Length') or []
    if h.headers.get('Transfer-Encoding') or len(sizes) > 1 or (sizes and not (sizes[0].isascii() and sizes[0].isdigit())):
        return None
    return int(sizes[0]) if sizes else 0


# Sites at one address share the browser's cookies for it, so each site's are kept apart here, where they pass: cms_session of
# site 3 is cms_session-s3 in the browser. A site gets its own under their usual names, and never another's, or ours.
PRIVATE = re.compile(r'(?:__Host-)?cms_(?:session|state|wm_state|cf_state)')
MARKED = re.compile(r'(.+)-s(\d+)')


def cookies_in(header, sid):
    """The Cookie header as site sid should see it."""
    mine, rest = [], []
    for part in (x.strip() for x in header.split(';')):
        name, _, value = part.partition('=')
        m = MARKED.fullmatch(name)
        if m and PRIVATE.fullmatch(m[1]):
            if int(m[2]) == sid:
                mine.append(f'{m[1]}={value}')
        elif part and not PRIVATE.fullmatch(name):
            rest.append(part)
    return '; '.join(mine + rest)


def cookie_out(header, sid):
    """A Set-Cookie of site sid as the browser should keep it."""
    name, eq, rest = header.partition('=')
    return f'{name}-s{sid}={rest}' if eq and PRIVATE.fullmatch(name.strip()) else header


def forward(h, port, sid=0):
    """sid: the site, when it answers below a path of an address others use too."""
    n = body_length(h)
    if n is None:
        return page(h, 411, 'The request could not be read', 'It did not say how long it is.')
    drop = HOP | OURS | {x.strip().lower() for x in (h.headers.get('Connection') or '').split(',')}
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=900)      # an AI answer or a large upload may take minutes
    started = False
    try:
        try:
            c.connect()
        except OSError:
            return starting(h)
        c.putrequest(h.command, h.path, skip_host=True, skip_accept_encoding=True)
        c.putheader('Host', h.headers.get('Host') or '')
        for k, v in h.headers.items():
            if k.lower() not in drop:
                if sid and k.lower() == 'cookie':
                    v = cookies_in(v, sid)
                c.putheader(k, v.encode('latin-1', 'replace'))
        c.putheader('X-Forwarded-For', clientip.visitor(h))
        c.putheader('X-Forwarded-Proto', scheme(h))
        if n or h.command in ('POST', 'PUT', 'PATCH'):
            c.putheader('Content-Length', str(n))
        c.putheader('Connection', 'close')
        c.endheaders()
        left, cut = n, False
        while left:
            data = h.rfile.read(min(CHUNK, left))
            if not data:
                return                                     # the visitor left in the middle of an upload
            left -= len(data)
            try:
                if not cut:
                    c.send(data)
            except OSError:
                cut = True                                 # answered before reading it all (too large): read on, then pass the answer
        r = c.getresponse()
        h.send_response_only(r.status, r.reason)
        started = True
        for k, v in r.getheaders():
            if k.lower() not in HOP:
                if sid and k.lower() == 'set-cookie':
                    v = cookie_out(v, sid)
                # a header folded over two lines arrives with its line break: ours go out on one line
                h.send_header(k.replace('\r', '').replace('\n', ''), v.replace('\r', '').replace('\n', ''))
        h.send_header('Connection', 'close')
        h.end_headers()
        if h.command != 'HEAD':
            while True:
                data = r.read1(CHUNK)
                if not data:
                    break
                h.wfile.write(data)
    except (ValueError, http.client.InvalidURL):           # an address or header no server would accept
        if not started:
            page(h, 400, 'The request could not be read', 'Its address or headers are not valid.')
    except (OSError, http.client.HTTPException) as e:
        if not started:
            sys.stderr.write(f'{h.command} {h.headers.get("Host")}: the site did not answer ({type(e).__name__})\n')
            try:
                starting(h)
            except OSError:
                pass
    finally:
        c.close()
        h.close_connection = True


def page(h, status, title, text, refresh=0, headers=()):
    body = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta name="robots" content="noindex">' + (f'<meta http-equiv="refresh" content="{refresh}">' if refresh else '') +
            f'<title>{html.escape(title)}</title></head><body style="font:16px/1.55 system-ui,sans-serif;max-width:34rem;margin:20vh auto;'
            f'padding:0 1.25rem;color:#2A2D3A"><h1 style="font-size:1.35rem;margin:0 0 .5rem;font-weight:600">{html.escape(title)}</h1>'
            f'<p style="margin:0;color:#5E6272">{html.escape(text)}</p></body></html>').encode()
    h.send_response_only(status)
    for k, v in (('Content-Type', 'text/html; charset=utf-8'), ('Content-Length', str(len(body))), ('Cache-Control', 'no-store'),
                 ('Connection', 'close'), *headers):
        h.send_header(k, v)
    h.end_headers()
    if h.command != 'HEAD':
        h.wfile.write(body)
    h.close_connection = True


def starting(h):
    page(h, 503, 'The site is starting', 'This page reloads by itself.', refresh=3, headers=[('Retry-After', '3')])


def paused(h):
    page(h, 503, 'This site is paused', 'It will be back later.', headers=[('Retry-After', '3600')])


def unknown(h):
    page(h, 404, 'There is no site here', 'No site uses this address.')
