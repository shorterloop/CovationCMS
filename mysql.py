"""A small MySQL / MariaDB client in plain Python (standard library only), so the CMS needs nothing installed.

    db = mysql.connect(host='127.0.0.1', port=3306, user='cms', password='…', database='cms')
    db.execute('INSERT INTO t (a, b) VALUES (%s, %s)', ('x', 2))     -> rows affected
    db.query('SELECT a, b FROM t WHERE a = %s', ('x',))              -> [{'a': 'x', 'b': 2}]
    db.close()

Speaks the MySQL client protocol: handshake v10, TLS when the server offers it, mysql_native_password and
caching_sha2_password (fast path, and full authentication over TLS or with the server's RSA key),
sha256_password (over TLS, or RSA-encrypted with the key the server sends), auth switch,
text-protocol queries, packets over 16 MB. Values are escaped client-side; %s placeholders only.
"""
import datetime
import decimal
import hashlib
import os
import socket
import ssl
import struct

CLIENT_LONG_PASSWORD, CLIENT_FOUND_ROWS, CLIENT_LONG_FLAG, CLIENT_CONNECT_WITH_DB = 0x1, 0x2, 0x4, 0x8
CLIENT_PROTOCOL_41, CLIENT_SSL, CLIENT_TRANSACTIONS, CLIENT_SECURE_CONNECTION = 0x200, 0x800, 0x2000, 0x8000
CLIENT_MULTI_RESULTS, CLIENT_PLUGIN_AUTH, CLIENT_PLUGIN_AUTH_LENENC = 0x20000, 0x80000, 0x200000
UTF8MB4 = 45                    # utf8mb4_general_ci: known to MySQL 5.5+ and every MariaDB
MAX_PACKET = 0xFFFFFF
NO_BACKSLASH_ESCAPES = 0x200

INT_TYPES = {1, 2, 3, 8, 9, 13, 16}          # tiny, short, long, longlong, int24, year, bit
FLOAT_TYPES = {4, 5}
DECIMAL_TYPES = {0, 246}


class Error(Exception):
    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code


class ConnectionLost(Error):
    pass


# ---------------------------------------------------------------- RSA-OAEP (SHA-1), for caching_sha2_password without TLS

def _der(data, i):
    tag, length = data[i], data[i + 1]
    i += 2
    if length & 0x80:
        n = length & 0x7F
        length = int.from_bytes(data[i:i + n], 'big')
        i += n
    return tag, data[i:i + length], i + length


def _rsa_key(pem):
    import base64
    body = b''.join(line for line in pem.strip().splitlines() if not line.startswith(b'-----'))
    der = base64.b64decode(body)
    _, spki, _ = _der(der, 0)                    # SubjectPublicKeyInfo
    _, _, i = _der(spki, 0)                      # AlgorithmIdentifier
    _, bits, _ = _der(spki, i)                   # BIT STRING
    _, seq, _ = _der(bits[1:], 0)                # RSAPublicKey
    _, n, j = _der(seq, 0)
    _, e, _ = _der(seq, j)
    return int.from_bytes(n, 'big'), int.from_bytes(e, 'big')


def _mgf1(seed, length):
    out, c = b'', 0
    while len(out) < length:
        out += hashlib.sha1(seed + c.to_bytes(4, 'big')).digest()
        c += 1
    return out[:length]


def rsa_oaep_encrypt(pem, message):
    n, e = _rsa_key(pem)
    k = (n.bit_length() + 7) // 8
    h = 20
    if len(message) > k - 2 * h - 2:
        raise Error('The password is too long for the server key')
    db = hashlib.sha1(b'').digest() + b'\0' * (k - len(message) - 2 * h - 2) + b'\1' + message
    seed = os.urandom(h)
    masked_db = bytes(a ^ b for a, b in zip(db, _mgf1(seed, k - h - 1)))
    masked_seed = bytes(a ^ b for a, b in zip(seed, _mgf1(masked_db, h)))
    return pow(int.from_bytes(b'\0' + masked_seed + masked_db, 'big'), e, n).to_bytes(k, 'big')


# ---------------------------------------------------------------- scrambles

def native_scramble(password, nonce):
    if not password:
        return b''
    p1 = hashlib.sha1(password.encode()).digest()
    p2 = hashlib.sha1(p1).digest()
    p3 = hashlib.sha1(nonce + p2).digest()
    return bytes(a ^ b for a, b in zip(p1, p3))


def sha2_scramble(password, nonce):
    if not password:
        return b''
    p1 = hashlib.sha256(password.encode()).digest()
    p2 = hashlib.sha256(hashlib.sha256(p1).digest() + nonce).digest()
    return bytes(a ^ b for a, b in zip(p1, p2))


# ---------------------------------------------------------------- escaping

def escape(v, no_backslash=False):
    if v is None:
        return 'NULL'
    if isinstance(v, bool):
        return '1' if v else '0'
    if isinstance(v, (int, float, decimal.Decimal)):
        return repr(v) if isinstance(v, float) else str(v)
    if isinstance(v, (bytes, bytearray)):
        return "X'" + bytes(v).hex() + "'"
    if isinstance(v, datetime.datetime):
        v = v.strftime('%Y-%m-%d %H:%M:%S.%f')
    elif isinstance(v, datetime.date):
        v = v.isoformat()
    s = str(v)
    if no_backslash:
        return "'" + s.replace("'", "''") + "'"
    return "'" + (s.replace('\\', '\\\\').replace('\0', '\\0').replace('\n', '\\n').replace('\r', '\\r')
                  .replace("'", "\\'").replace('"', '\\"').replace('\x1a', '\\Z')) + "'"


def ident(name):
    """A table or column name: letters, digits and _ only."""
    if not name or not all(c.isalnum() or c == '_' for c in name):
        raise Error(f'Not a valid name: {name!r}')
    return '`' + name + '`'


# ---------------------------------------------------------------- the connection

class Connection:
    def __init__(self, host='127.0.0.1', port=3306, user='', password='', database='', unix_socket='',
                 tls='preferred', timeout=10):
        self.host, self.port, self.user, self.password, self.database = host, int(port or 3306), user, password, database
        self.unix_socket, self.tls, self.timeout = unix_socket, tls, timeout
        self.sock, self.seq, self.secure, self.server_status = None, 0, False, 0
        self.server_version = ''
        self._connect()

    # -- low level
    def _read_exact(self, n):
        buf = b''
        while len(buf) < n:
            try:
                chunk = self.sock.recv(n - len(buf))
            except (OSError, ssl.SSLError) as e:
                raise ConnectionLost(f'Lost the connection to the database: {e}', 2013)
            if not chunk:
                raise ConnectionLost('The database closed the connection', 2013)
            buf += chunk
        return buf

    def _read(self):
        out = b''
        while True:
            head = self._read_exact(4)
            length = head[0] | head[1] << 8 | head[2] << 16
            self.seq = (head[3] + 1) & 0xFF
            out += self._read_exact(length)
            if length < MAX_PACKET:
                return out

    def _write(self, payload):
        try:
            while True:
                part, payload = payload[:MAX_PACKET], payload[MAX_PACKET:]
                self.sock.sendall(struct.pack('<I', len(part))[:3] + bytes([self.seq]) + part)
                self.seq = (self.seq + 1) & 0xFF
                if len(part) < MAX_PACKET:
                    return
        except (OSError, ssl.SSLError) as e:
            raise ConnectionLost(f'Lost the connection to the database: {e}', 2013)

    @staticmethod
    def _lenenc(data, i):
        b = data[i]
        if b < 0xFB:
            return b, i + 1
        if b == 0xFB:
            return None, i + 1
        if b == 0xFC:
            return struct.unpack_from('<H', data, i + 1)[0], i + 3
        if b == 0xFD:
            return int.from_bytes(data[i + 1:i + 4], 'little'), i + 4
        return struct.unpack_from('<Q', data, i + 1)[0], i + 9

    @staticmethod
    def _lenenc_bytes(b):
        n = len(b)
        if n < 0xFB:
            return bytes([n]) + b
        if n < 1 << 16:
            return b'\xfc' + struct.pack('<H', n) + b
        if n < 1 << 24:
            return b'\xfd' + n.to_bytes(3, 'little') + b
        return b'\xfe' + struct.pack('<Q', n) + b

    def _error(self, p):
        code = struct.unpack_from('<H', p, 1)[0]
        msg = p[9:] if p[3:4] == b'#' else p[3:]
        return Error(msg.decode('utf-8', 'replace'), code)

    def _ok(self, p):
        affected, i = self._lenenc(p, 1)
        insert_id, i = self._lenenc(p, i)
        self.server_status = struct.unpack_from('<H', p, i)[0]
        self.insert_id = insert_id
        return affected

    # -- connecting
    def _connect(self):
        try:
            if self.unix_socket:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                self.sock.settimeout(self.timeout)
                self.sock.connect(self.unix_socket)
            else:
                self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
                self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError as e:
            raise Error(f'Could not reach the database at {self.unix_socket or f"{self.host}:{self.port}"}: {e.strerror or e}', 2003)
        self.seq = 0
        p = self._read()
        if p[0] == 0xFF:
            raise self._error(p)
        if p[0] != 10:
            raise Error('This server does not speak the MySQL protocol version 10')
        end = p.index(b'\0', 1)
        self.server_version = p[1:end].decode()
        i = end + 1 + 4
        nonce = p[i:i + 8]
        i += 9
        caps = struct.unpack_from('<H', p, i)[0]
        i += 2 + 1 + 2
        caps |= struct.unpack_from('<H', p, i)[0] << 16
        i += 2
        auth_len = p[i]
        i += 11
        if caps & CLIENT_SECURE_CONNECTION:
            n = max(13, auth_len - 8)
            nonce += p[i:i + n].rstrip(b'\0')
            i += n
        plugin = p[i:p.index(b'\0', i)].decode() if caps & CLIENT_PLUGIN_AUTH and b'\0' in p[i:] else 'mysql_native_password'

        flags = (CLIENT_LONG_PASSWORD | CLIENT_FOUND_ROWS | CLIENT_LONG_FLAG | CLIENT_PROTOCOL_41 | CLIENT_TRANSACTIONS
                 | CLIENT_SECURE_CONNECTION | CLIENT_MULTI_RESULTS | CLIENT_PLUGIN_AUTH | CLIENT_PLUGIN_AUTH_LENENC)
        if self.database:
            flags |= CLIENT_CONNECT_WITH_DB
        want_tls = self.tls in ('preferred', 'required', 'verify') and not self.unix_socket
        if want_tls and caps & CLIENT_SSL:
            flags |= CLIENT_SSL
            self._write(struct.pack('<IIB', flags, MAX_PACKET, UTF8MB4) + b'\0' * 23)
            ctx = ssl.create_default_context()
            if self.tls != 'verify':
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
            try:
                self.sock = ctx.wrap_socket(self.sock, server_hostname=self.host if self.tls == 'verify' else None)
            except (ssl.SSLError, OSError) as e:
                raise Error(f'The secure connection to the database failed: {e}', 2026)
            self.secure = True
        elif self.tls in ('required', 'verify'):
            raise Error('The database does not offer a secure (TLS) connection', 2026)
        flags &= caps | CLIENT_SSL

        auth = self._scramble(plugin, nonce)
        resp = struct.pack('<IIB', flags, MAX_PACKET, UTF8MB4) + b'\0' * 23 + self.user.encode() + b'\0'
        resp += self._lenenc_bytes(auth) if flags & CLIENT_PLUGIN_AUTH_LENENC else bytes([len(auth)]) + auth
        if self.database:
            resp += self.database.encode() + b'\0'
        resp += plugin.encode() + b'\0'
        self._write(resp)
        self._auth_loop(plugin, nonce)
        self.no_backslash = bool(self.server_status & NO_BACKSLASH_ESCAPES)
        self.execute("SET NAMES utf8mb4")

    def _scramble(self, plugin, nonce):
        if plugin == 'caching_sha2_password':
            return sha2_scramble(self.password, nonce[:20])
        if plugin == 'mysql_native_password':
            return native_scramble(self.password, nonce[:20])
        if plugin == 'sha256_password':
            if self.secure:                              # TLS: the password itself (a Unix socket does not count here)
                return self.password.encode() + b'\0'
            return b'\x01' if self.password else b'\0'  # ask for the server's RSA key, then send it encrypted
        if plugin == 'mysql_clear_password':
            if not self.secure and not self.unix_socket:
                raise Error('The database asks for the password in clear text without a secure connection; refused')
            return self.password.encode() + b'\0'
        raise Error(f'The database uses sign-in method {plugin}, which this CMS does not support. '
                    'Use caching_sha2_password, sha256_password or mysql_native_password for the CMS user.')

    def _auth_loop(self, plugin, nonce):
        while True:
            p = self._read()
            if p[0] == 0x00:
                self._ok(p)
                return
            if p[0] == 0xFF:
                e = self._error(p)
                if e.code == 1045:
                    raise Error('The database refused the user name or password', 1045)
                if e.code == 1049:
                    raise Error(f'There is no database called {self.database}. Create it first.', 1049)
                raise e
            if p[0] == 0xFE:                     # auth switch
                end = p.index(b'\0', 1)
                plugin = p[1:end].decode()
                nonce = p[end + 1:].rstrip(b'\0')
                self._write(self._scramble(plugin, nonce))
                continue
            if p[0] == 0x01 and plugin == 'sha256_password':   # the server's public key, as asked
                pw = self.password.encode() + b'\0'
                xored = bytes(c ^ nonce[i % len(nonce[:20])] for i, c in enumerate(pw))
                self._write(rsa_oaep_encrypt(p[1:], xored))
                continue
            if p[0] == 0x01 and plugin == 'caching_sha2_password':
                if p[1:2] == b'\x03':            # fast authentication worked; the OK packet follows
                    continue
                if p[1:2] == b'\x04':            # full authentication
                    pw = self.password.encode() + b'\0'
                    if self.secure or self.unix_socket:
                        self._write(pw)
                    else:
                        self._write(b'\x02')     # ask for the server's public key
                        key = self._read()[1:]
                        xored = bytes(c ^ nonce[i % len(nonce[:20])] for i, c in enumerate(pw))
                        self._write(rsa_oaep_encrypt(key, xored))
                    continue
            raise Error('Unexpected reply while signing in to the database')

    # -- queries
    def _format(self, sql, params):
        if params is None:
            return sql
        return sql % tuple(escape(v, self.no_backslash) for v in params)

    def _command(self, sql):
        self.seq = 0
        self._write(b'\x03' + sql.encode('utf-8'))

    def _result(self):
        p = self._read()
        if p[0] == 0x00:
            return self._ok(p), None
        if p[0] == 0xFF:
            raise self._error(p)
        count, _ = self._lenenc(p, 0)
        cols = []
        for _ in range(count):
            c = self._read()
            i, parts = 0, []
            for _ in range(6):
                n, i = self._lenenc(c, i)
                parts.append(c[i:i + n])
                i += n
            i += 1
            charset, _length, ctype, flags = struct.unpack_from('<HIBH', c, i)
            cols.append((parts[4].decode(), ctype, charset))
        p = self._read()                         # EOF after the column definitions
        rows = []
        while True:
            p = self._read()
            if p[0] == 0xFE and len(p) < 9:
                self.server_status = struct.unpack_from('<H', p, 3)[0] if len(p) >= 5 else 0
                break
            if p[0] == 0xFF:
                raise self._error(p)
            row, i = {}, 0
            for name, ctype, charset in cols:
                n, i = self._lenenc(p, i)
                if n is None:
                    row[name] = None
                    continue
                raw = p[i:i + n]
                i += n
                if ctype in INT_TYPES:
                    row[name] = int(raw) if ctype != 16 else int.from_bytes(raw, 'big')
                elif ctype in FLOAT_TYPES:
                    row[name] = float(raw)
                elif ctype in DECIMAL_TYPES:
                    row[name] = decimal.Decimal(raw.decode())
                elif charset == 63 and ctype in (249, 250, 251, 252, 253, 254, 15):
                    row[name] = raw          # binary strings and blobs
                else:
                    row[name] = raw.decode('utf-8', 'replace')
            rows.append(row)
        return len(rows), rows

    def query(self, sql, params=None):
        """Rows as dicts."""
        self._command(self._format(sql, params))
        _, rows = self._result()
        self._drain()
        return rows or []

    def execute(self, sql, params=None):
        """Rows affected."""
        self._command(self._format(sql, params))
        n, _ = self._result()
        self._drain()
        return n

    def _drain(self):
        while self.server_status & 0x08:         # SERVER_MORE_RESULTS_EXISTS
            self._result()

    def ping(self):
        self.seq = 0
        self._write(b'\x0e')
        p = self._read()
        if p[0] != 0:
            raise self._error(p)

    def close(self):
        try:
            self.seq = 0
            self._write(b'\x01')
        except Error:
            pass
        try:
            self.sock.close()
        except OSError:
            pass


def connect(**kw):
    return Connection(**kw)
