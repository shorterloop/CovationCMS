"""Network helpers for features/webmaster.py. Standard library only.

    safe_fetch(url)                  fetch a page of the customer's own site from the internet, SSRF-safe:
                                     http/https on ports 80/443 only, the host is resolved once and the connection is
                                     pinned to that address (no DNS rebinding), private, loopback, link-local, carrier-grade
                                     NAT, multicast, reserved and cloud metadata addresses are refused, every redirect is
                                     checked again, with a timeout and a size cap.
                                     CMS_CRAWL_ALLOW_PRIVATE=1 (tests only) allows loopback and private addresses and any port.
    call_json(method, url, ...)      one JSON request to a fixed, trusted API (Google, Bing, IndexNow, PageSpeed).
                                     Raises ApiError with the HTTP status and the API's own message.
"""
import http.client
import ipaddress
import json
import os
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = 'CovationLabsCMS/1.0 (+site health check)'
METADATA = {'169.254.169.254', '169.254.170.2', 'fd00:ec2::254', '100.100.100.200', '192.0.0.192'}


class FetchError(Exception):
    pass


class ApiError(Exception):
    """An API answered with an error, or could not be reached (status 0)."""

    def __init__(self, status, message, data=None, headers=None):
        super().__init__(message)
        self.status, self.data, self.headers = status, data, headers or {}


def _private_ok():
    return os.environ.get('CMS_CRAWL_ALLOW_PRIVATE') == '1'


def ip_allowed(text):
    ip = ipaddress.ip_address(text.split('%', 1)[0])
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if str(ip) in METADATA or ip.is_multicast or ip.is_unspecified:
        return False
    if _private_ok():
        return True
    return ip.is_global and not ip.is_reserved and not ip.is_link_local and not ip.is_private and not ip.is_loopback


def resolve(host, port):
    """One lookup; every address it returns must be public. Only these addresses are connected to (in order)."""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror:
        raise FetchError(f'{host} could not be found (DNS)')
    ips = list(dict.fromkeys(i[4][0] for i in infos))
    if not ips:
        raise FetchError(f'{host} could not be found (DNS)')
    for ip in ips:
        if not ip_allowed(ip):
            raise FetchError(f'{host} points to a private or reserved address; it is not fetched')
    return ips


def _connect(ips, port, timeout):
    """A socket to the first of the checked addresses that answers. Never a new DNS lookup."""
    err = None
    for ip in ips:
        try:
            return socket.create_connection((ip, port), timeout), ip
        except OSError as e:
            err = e
    raise err or OSError('no address')


class _PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, ips, port, timeout):
        super().__init__(host, port, timeout=timeout)
        self._ips, self.ip = ips, ''

    def connect(self):
        self.sock, self.ip = _connect(self._ips, self.port, self.timeout)


class _PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, ips, port, timeout):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._ips, self.ip = ips, ''

    def connect(self):
        sock, self.ip = _connect(self._ips, self.port, self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


def safe_fetch(url, max_bytes=65536, timeout=8, max_redirects=3):
    """GET url. Returns {status, url (final), ip, body (bytes), truncated, redirects, contentType}."""
    deadline = time.time() + timeout * (max_redirects + 1)
    redirects = []
    for _ in range(max_redirects + 1):
        u = urllib.parse.urlsplit(url)
        if u.scheme not in ('http', 'https') or not u.hostname:
            raise FetchError('Only http and https addresses are fetched')
        if u.username or u.password:
            raise FetchError('Addresses with a user name or password are not fetched')
        port = u.port or (443 if u.scheme == 'https' else 80)
        if port not in (80, 443) and not _private_ok():
            raise FetchError('Only the standard ports 80 and 443 are fetched')
        ips = resolve(u.hostname, port)
        conn_cls = _PinnedHTTPS if u.scheme == 'https' else _PinnedHTTP
        conn = conn_cls(u.hostname, ips, port, max(1.0, min(timeout, deadline - time.time())))
        path = (u.path or '/') + (('?' + u.query) if u.query else '')
        try:
            conn.request('GET', path, headers={'User-Agent': USER_AGENT, 'Accept': '*/*', 'Accept-Encoding': 'identity'})
            r = conn.getresponse()
            if r.status in (301, 302, 303, 307, 308) and r.getheader('Location'):
                nxt = urllib.parse.urljoin(url, r.getheader('Location'))
                redirects.append({'status': r.status, 'to': nxt})
                url = nxt
                continue
            body = r.read(max_bytes + 1)
            return {'status': r.status, 'url': url, 'ip': conn.ip, 'body': body[:max_bytes], 'truncated': len(body) > max_bytes,
                    'redirects': redirects, 'contentType': r.getheader('Content-Type') or ''}
        except (OSError, http.client.HTTPException, ssl.SSLError) as e:
            raise FetchError(f'{u.hostname} did not answer: {e.__class__.__name__}: {str(e)[:120]}')
        finally:
            conn.close()
    raise FetchError(f'More than {max_redirects} redirects')


def call_json(method, url, body=None, headers=None, form=None, timeout=30):
    """A JSON API request. Returns (status, data, headers). Raises ApiError (status 0 when unreachable)."""
    h = {'User-Agent': USER_AGENT, 'Accept': 'application/json', **(headers or {})}
    data = None
    if form is not None:
        data = urllib.parse.urlencode(form).encode()
        h['Content-Type'] = 'application/x-www-form-urlencoded'
    elif body is not None:
        data = json.dumps(body).encode()
        h['Content-Type'] = 'application/json; charset=utf-8'
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(20 * 1024 * 1024)
            try:
                parsed = json.loads(raw) if raw.strip() else None
            except ValueError:
                parsed = raw.decode('utf-8', 'replace')[:500]
            return r.status, parsed, dict(r.headers)
    except urllib.error.HTTPError as e:
        raw = e.read(200000) if e.fp else b''
        try:
            parsed = json.loads(raw) if raw.strip() else None
        except ValueError:
            parsed = raw.decode('utf-8', 'replace')[:500]
        raise ApiError(e.code, _message(parsed) or e.reason or f'HTTP {e.code}', parsed, dict(e.headers or {}))
    except (OSError, http.client.HTTPException) as e:
        raise ApiError(0, f'could not be reached ({e.__class__.__name__})')


def _message(data):
    """The human message inside an API's error answer (Google, Bing and OAuth shapes)."""
    if isinstance(data, dict):
        err = data.get('error')
        if isinstance(err, dict):
            return str(err.get('message') or err.get('status') or '')[:300]
        if isinstance(err, str):
            return (err + (': ' + str(data.get('error_description')) if data.get('error_description') else ''))[:300]
        if data.get('Message'):
            return str(data['Message'])[:300]
    if isinstance(data, str):
        return data[:300]
    return ''


def retry_after(headers, default):
    v = (headers or {}).get('Retry-After') or (headers or {}).get('retry-after')
    try:
        return max(1.0, min(float(v), 3600.0))
    except (TypeError, ValueError):
        return default
