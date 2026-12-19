"""Fetching the live site for Website health, safely. Only the standard library.

    f = Fetcher(allowed_hosts={'www.example.com', 'example.com'}, allowed_ports={443, 80})
    r = f.get('https://www.example.com/about/')   # {'url', 'status', 'headers', 'body', 'hops', 'error', 'final'}

The rules, for every request and for every redirect hop:
- only http and https, only the site's own configured host names and ports;
- the name is resolved once, every address it resolves to must be public (no private, loopback, link-local, multicast,
  reserved, shared or cloud metadata address), and the connection goes to that address (a DNS answer that changes
  between the check and the connection cannot redirect it: DNS-rebinding safe); TLS still checks the certificate
  against the host name;
- redirects are followed by hand (at most MAX_HOPS), each Location re-checked by the rules above;
- timeouts on connect and read, a cap on the body read (MAX_BYTES), a limit on requests in flight (CONCURRENCY),
  a gap between requests to one host (RATE_SECONDS), each address fetched once per Fetcher (dedupe), and up to two
  retries for errors that may pass (timeouts, resets, 429/502/503/504).

CMS_CRAWL_ALLOW_PRIVATE=1 lets the fetcher reach private and loopback addresses (127.0.0.1) and any port of an allowed
host. It is for automated tests only: never set it on a server.
"""
import apppath  # noqa: E402  (the admin's address: /admin or ADMIN_PATH)
import http.client
import ipaddress
import os
import socket
import ssl
import threading
import time
import urllib.parse

MAX_HOPS = 5
MAX_BYTES = 2 * 1024 * 1024
CONNECT_TIMEOUT = 6
READ_TIMEOUT = 12
CONCURRENCY = 4
RATE_SECONDS = 0.25
RETRIES = 2
USER_AGENT = 'CovationLabs-HealthCheck/1.0 (+site owner audit)'
METADATA = {ipaddress.ip_address('169.254.169.254'), ipaddress.ip_address('fd00:ec2::254'), ipaddress.ip_address('100.100.100.200')}
TRANSIENT_STATUS = {429, 502, 503, 504}


class Blocked(Exception):
    """A request the rules refuse (never retried)."""


def allow_private():
    return os.environ.get('CMS_CRAWL_ALLOW_PRIVATE') == '1'


def resolve(host):
    """Every address host resolves to. Tests replace this to simulate DNS."""
    infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    return sorted({i[4][0] for i in infos})


def public_ip(ip):
    a = ipaddress.ip_address(ip)
    if isinstance(a, ipaddress.IPv6Address) and a.ipv4_mapped:
        a = a.ipv4_mapped
    if a in METADATA:
        return False
    return a.is_global and not (a.is_private or a.is_loopback or a.is_link_local or a.is_multicast or a.is_reserved or a.is_unspecified)


def check_ip(ip):
    if not public_ip(ip) and not allow_private():
        raise Blocked(f'{ip} is a private or internal address')
    if ipaddress.ip_address(ip) in METADATA:
        raise Blocked(f'{ip} is a cloud metadata address')


def connect(ip, port, host, scheme, timeout):
    """An HTTP(S) connection to exactly ip:port that speaks to host (Host header, TLS name). Tests replace this."""
    if scheme == 'https':
        ctx = ssl.create_default_context()

        class Conn(http.client.HTTPSConnection):
            def connect(self):
                sock = socket.create_connection((ip, port), timeout=timeout)
                self.sock = ctx.wrap_socket(sock, server_hostname=host)
        return Conn(host, port, timeout=timeout, context=ctx)

    class Plain(http.client.HTTPConnection):
        def connect(self):
            self.sock = socket.create_connection((ip, port), timeout=timeout)
    return Plain(host, port, timeout=timeout)


class Fetcher:
    def __init__(self, allowed_hosts, allowed_ports=(80, 443), cancelled=None, max_bytes=MAX_BYTES):
        self.hosts = {h.lower().rstrip('.') for h in allowed_hosts if h}
        self.ports = set(allowed_ports)
        self.max_bytes = max_bytes
        self.cancelled = cancelled or (lambda: False)
        self.sem = threading.BoundedSemaphore(CONCURRENCY)
        self.lock = threading.Lock()
        self.last = {}           # host -> time of the last request
        self.cache = {}          # url -> result (dedupe)
        self.requests = 0

    def check_url(self, url):
        u = urllib.parse.urlsplit(url)
        if u.scheme not in ('http', 'https'):
            raise Blocked(f'{u.scheme or "that"} addresses are not fetched')
        host = (u.hostname or '').lower().rstrip('.')
        if not host or host not in self.hosts:
            raise Blocked(f'{host or "that address"} is not one of the site\'s own addresses')
        if u.username or u.password:
            raise Blocked('addresses with a user name are not fetched')
        port = u.port or (443 if u.scheme == 'https' else 80)
        if port not in self.ports and not allow_private():
            raise Blocked(f'port {port} is not fetched')
        path = (u.path or '/') + (f'?{u.query}' if u.query else '')
        if apppath.is_app(path) or path.startswith(('/api/', '/preview', '/env/', '/theme-preview/', '/staging')):
            raise Blocked('admin, preview and environment addresses are never crawled')
        return u, host, port, path

    def _pace(self, host):
        while True:
            with self.lock:
                wait = self.last.get(host, 0) + RATE_SECONDS - time.time()
                if wait <= 0:
                    self.last[host] = time.time()
                    return
            time.sleep(min(wait, RATE_SECONDS))

    def _once(self, url, method):
        u, host, port, path = self.check_url(url)
        try:
            ips = resolve(host)                 # resolved once; the connection goes to the address checked here
        except OSError as e:
            raise OSError(f'{host} does not resolve ({e})')
        if not ips:
            raise OSError(f'{host} does not resolve')
        for ip in ips:                          # every answer must be public: a mixed answer is refused
            check_ip(ip)
        ip = ips[0]
        self._pace(host)
        with self.sem:
            self.requests += 1
            conn = connect(ip, port, host, u.scheme, CONNECT_TIMEOUT)
            try:
                conn.request(method, path, headers={'Host': host if port in (80, 443) else f'{host}:{port}', 'User-Agent': USER_AGENT,
                                                    'Accept': 'text/html,application/xhtml+xml,*/*;q=0.5', 'Accept-Encoding': 'identity',
                                                    'Connection': 'close'})
                if conn.sock:
                    conn.sock.settimeout(READ_TIMEOUT)
                r = conn.getresponse()
                body = b''
                if method != 'HEAD':
                    body = r.read(self.max_bytes + 1)
                headers = {k.lower(): v for k, v in r.getheaders()}
                return {'status': r.status, 'headers': headers, 'body': body[:self.max_bytes], 'truncated': len(body) > self.max_bytes, 'ip': ip}
            finally:
                conn.close()

    def get(self, url, method='GET'):
        """Fetch url, following redirects within the rules. Never raises: problems are in 'error' ('blocked' says why)."""
        key = (method, url)
        with self.lock:
            if key in self.cache:
                return self.cache[key]
        hops, cur, out = [], url, None
        seen = set()
        for _ in range(MAX_HOPS + 1):
            if self.cancelled():
                out = {'error': 'cancelled'}
                break
            if cur in seen:
                out = {'error': 'redirect loop', 'loop': True}
                break
            seen.add(cur)
            res, err = None, None
            for attempt in range(RETRIES + 1):
                try:
                    res = self._once(cur, method)
                    if res['status'] in TRANSIENT_STATUS and attempt < RETRIES:
                        time.sleep(0.6 * (attempt + 1))
                        continue
                    break
                except Blocked as e:
                    err = {'error': str(e), 'blocked': True}
                    break
                except (socket.timeout, TimeoutError, ConnectionError, http.client.HTTPException, OSError, ssl.SSLError) as e:
                    err = {'error': str(e)[:200] or e.__class__.__name__}
                    if attempt < RETRIES and not isinstance(e, ssl.SSLCertVerificationError):
                        time.sleep(0.6 * (attempt + 1))
                        continue
                    break
            if err and not res:
                out = err
                break
            if res['status'] in (301, 302, 303, 307, 308) and res['headers'].get('location'):
                nxt = urllib.parse.urljoin(cur, res['headers']['location'])
                hops.append({'url': cur, 'status': res['status'], 'to': nxt})
                cur = nxt
                continue
            out = res
            break
        else:
            out = {'error': f'more than {MAX_HOPS} redirects'}
        out = {**out, 'url': url, 'final': cur, 'hops': hops}
        with self.lock:
            self.cache[key] = out
        return out
