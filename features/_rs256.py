"""RS256 (RSASSA-PKCS1-v1_5 with SHA-256) signing in pure Python, for service-account JWTs (Firebase Hosting).

    key = load_pem(pem_text)          # PKCS#8 ('BEGIN PRIVATE KEY') or PKCS#1 ('BEGIN RSA PRIVATE KEY')
    sig = sign(key, b'message')       # bytes, as long as the modulus
    jwt = jwt_rs256({'iss': ...}, key)

A minimal DER reader: only what an RSA private key holds (SEQUENCE, INTEGER, OCTET STRING, OID, NULL).
Never log or show the key; errors say what is wrong with it, never what it contains.
"""
import base64
import hashlib
import json
import re

DIGEST_INFO_SHA256 = bytes.fromhex('3031300d060960864801650304020105000420')
RSA_OID = bytes.fromhex('2a864886f70d010101')        # 1.2.840.113549.1.1.1 rsaEncryption


class KeyError_(ValueError):
    pass


def _tlv(data, i):
    """One DER element at i: (tag, value bytes, next index)."""
    if i + 2 > len(data):
        raise KeyError_('The private key is cut short.')
    tag, n = data[i], data[i + 1]
    i += 2
    if n & 0x80:
        k = n & 0x7f
        if not 0 < k <= 4 or i + k > len(data):
            raise KeyError_('The private key is not valid DER.')
        n = int.from_bytes(data[i:i + k], 'big')
        i += k
    if i + n > len(data):
        raise KeyError_('The private key is cut short.')
    return tag, data[i:i + n], i + n


def _seq(data):
    """The elements of a SEQUENCE's contents: [(tag, value)]."""
    out, i = [], 0
    while i < len(data):
        tag, val, i = _tlv(data, i)
        out.append((tag, val))
    return out


def _ints(items):
    vals = []
    for tag, val in items:
        if tag != 0x02:
            raise KeyError_('The private key is not an RSA key.')
        vals.append(int.from_bytes(val, 'big', signed=False))
    return vals


def _pkcs1(der):
    tag, body, _ = _tlv(der, 0)
    if tag != 0x30:
        raise KeyError_('The private key is not an RSA key.')
    items = _seq(body)
    if len(items) < 9:
        raise KeyError_('The private key is not an RSA key.')
    version, n, e, d, p, q, dp, dq, qi = _ints(items[:9])
    if n <= 0 or d <= 0 or p * q != n:
        raise KeyError_('The private key does not add up (it may be damaged).')
    return {'n': n, 'e': e, 'd': d, 'p': p, 'q': q, 'dp': dp, 'dq': dq, 'qi': qi}


def _pkcs8(der):
    tag, body, _ = _tlv(der, 0)
    if tag != 0x30:
        raise KeyError_('The private key is not valid DER.')
    items = _seq(body)
    if len(items) < 3 or items[0][0] != 0x02 or items[1][0] != 0x30 or items[2][0] != 0x04:
        raise KeyError_('The private key is not a PKCS#8 key.')
    alg = _seq(items[1][1])
    if not alg or alg[0][0] != 0x06 or alg[0][1] != RSA_OID:
        raise KeyError_('The private key is not an RSA key.')
    return _pkcs1(items[2][1])


def load_pem(text):
    """An RSA private key from PEM text (the private_key of a Google service-account JSON)."""
    text = str(text or '').replace('\\n', '\n')
    m = re.search(r'-----BEGIN (RSA )?PRIVATE KEY-----(.+?)-----END (RSA )?PRIVATE KEY-----', text, re.S)
    if not m:
        if 'ENCRYPTED' in text:
            raise KeyError_('The private key is protected by a passphrase. Use the key from a new service-account JSON file.')
        raise KeyError_('No private key found. Paste the whole service-account JSON file.')
    try:
        der = base64.b64decode(re.sub(r'\s+', '', m.group(2)), validate=True)
    except Exception:
        raise KeyError_('The private key is not valid base64.')
    return _pkcs1(der) if m.group(1) else _pkcs8(der)


def sign(key, message):
    """RSASSA-PKCS1-v1_5 signature of message with SHA-256."""
    n = key['n']
    k = (n.bit_length() + 7) // 8
    t = DIGEST_INFO_SHA256 + hashlib.sha256(message).digest()
    if k < len(t) + 11:
        raise KeyError_('The private key is too short.')
    em = b'\x00\x01' + b'\xff' * (k - len(t) - 3) + b'\x00' + t
    m = int.from_bytes(em, 'big')
    # CRT: much faster than pow(m, d, n), checked against the public key so a fault never leaks a bad signature
    m1, m2 = pow(m, key['dp'], key['p']), pow(m, key['dq'], key['q'])
    h = (key['qi'] * (m1 - m2)) % key['p']
    s = m2 + h * key['q']
    if pow(s, key['e'], n) != m:
        s = pow(m, key['d'], n)
    return s.to_bytes(k, 'big')


def verify(key, message, signature):
    """True when signature is a valid RS256 signature of message under the key's public half (for tests)."""
    n, e = key['n'], key['e']
    k = (n.bit_length() + 7) // 8
    if len(signature) != k:
        return False
    em = pow(int.from_bytes(signature, 'big'), e, n).to_bytes(k, 'big')
    t = DIGEST_INFO_SHA256 + hashlib.sha256(message).digest()
    return em == b'\x00\x01' + b'\xff' * (k - len(t) - 3) + b'\x00' + t


def b64url(b):
    return base64.urlsafe_b64encode(b).rstrip(b'=').decode()


def jwt_rs256(claims, key, kid=None):
    head = {'alg': 'RS256', 'typ': 'JWT', **({'kid': kid} if kid else {})}
    signing = b64url(json.dumps(head, separators=(',', ':')).encode()) + '.' + b64url(json.dumps(claims, separators=(',', ':')).encode())
    return signing + '.' + b64url(sign(key, signing.encode()))
