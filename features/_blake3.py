"""BLAKE3 (hash mode, 32-byte digest) in pure Python, for Cloudflare Pages asset keys (features/_deploy_cloudflare.py).

Follows the reference implementation (github.com/BLAKE3-team/BLAKE3, reference_impl/reference_impl.rs). Checked against the
official test vectors (test_vectors/test_vectors.json) and Cloudflare's own golden asset keys (workers-sdk,
packages/workers-utils/tests/asset-hash.test.ts). The compression function is generated once, unrolled, for speed: about
1-2 MB a second, so a deploy hashes a usual site in seconds; features/_deploy_cloudflare.py remembers keys between deploys.
"""
import struct

IV = (0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19)
PERM = (2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8)
CHUNK_START, CHUNK_END, PARENT, ROOT = 1, 2, 4, 8
CHUNK, BLOCK = 1024, 64
_W16 = struct.Struct('<16I')


def _build():
    """Source of compress(cv, m, counter, blen, flags) -> 16 words, with the 7 rounds and their message order unrolled."""
    order = list(range(16))
    lines = ['def compress(cv, m, t, blen, flags):',
             '    m0,m1,m2,m3,m4,m5,m6,m7,m8,m9,m10,m11,m12,m13,m14,m15 = m',
             '    v0,v1,v2,v3,v4,v5,v6,v7 = cv',
             f'    v8,v9,v10,v11 = {IV[0]},{IV[1]},{IV[2]},{IV[3]}',
             '    v12 = t & 0xFFFFFFFF; v13 = (t >> 32) & 0xFFFFFFFF; v14 = blen; v15 = flags']

    def g(a, b, c, d, x, y):
        a, b, c, d = f'v{a}', f'v{b}', f'v{c}', f'v{d}'
        return [f'    {a} = ({a} + {b} + m{x}) & 0xFFFFFFFF; {d} ^= {a}; {d} = (({d} >> 16) | ({d} << 16)) & 0xFFFFFFFF',
                f'    {c} = ({c} + {d}) & 0xFFFFFFFF; {b} ^= {c}; {b} = (({b} >> 12) | ({b} << 20)) & 0xFFFFFFFF',
                f'    {a} = ({a} + {b} + m{y}) & 0xFFFFFFFF; {d} ^= {a}; {d} = (({d} >> 8) | ({d} << 24)) & 0xFFFFFFFF',
                f'    {c} = ({c} + {d}) & 0xFFFFFFFF; {b} ^= {c}; {b} = (({b} >> 7) | ({b} << 25)) & 0xFFFFFFFF']
    for r in range(7):
        s = order
        for (a, b, c, d), (x, y) in zip(((0, 4, 8, 12), (1, 5, 9, 13), (2, 6, 10, 14), (3, 7, 11, 15),
                                         (0, 5, 10, 15), (1, 6, 11, 12), (2, 7, 8, 13), (3, 4, 9, 14)),
                                        ((0, 1), (2, 3), (4, 5), (6, 7), (8, 9), (10, 11), (12, 13), (14, 15))):
            lines += g(a, b, c, d, s[x], s[y])
        order = [s[p] for p in PERM]
    lines.append('    return (v0^v8, v1^v9, v2^v10, v3^v11, v4^v12, v5^v13, v6^v14, v7^v15, '
                 'v8^cv[0], v9^cv[1], v10^cv[2], v11^cv[3], v12^cv[4], v13^cv[5], v14^cv[6], v15^cv[7])')
    ns = {}
    exec(compile('\n'.join(lines), '<blake3>', 'exec'), ns)        # generated from constants above, never from input
    return ns['compress']


compress = _build()


def _words(block):
    if len(block) < BLOCK:
        block = block + bytes(BLOCK - len(block))
    return _W16.unpack(block)


def _chunk(data, start, end, counter):
    """The last block of one chunk, not yet compressed: (cv, words, counter, blen, flags)."""
    cv = IV
    pos = start
    flags = CHUNK_START
    while end - pos > BLOCK:
        cv = compress(cv, _W16.unpack_from(data, pos), counter, BLOCK, flags)[:8]
        flags = 0
        pos += BLOCK
    block = data[pos:end]
    return cv, _words(block), counter, len(block), flags | CHUNK_END


def _parent(left, right):
    return IV, left + right, 0, BLOCK, PARENT


def _cv(out):
    cv, words, counter, blen, flags = out
    return compress(cv, words, counter, blen, flags)[:8]


def blake3(data):
    """The 32-byte BLAKE3 hash of data (bytes)."""
    data = bytes(data)
    n = len(data)
    chunks = max(1, (n + CHUNK - 1) // CHUNK)
    stack = []
    for i in range(chunks - 1):
        cv = _cv(_chunk(data, i * CHUNK, (i + 1) * CHUNK, i))
        total = i + 1
        while total & 1 == 0:
            cv = _cv(_parent(stack.pop(), cv))
            total >>= 1
        stack.append(cv)
    out = _chunk(data, (chunks - 1) * CHUNK, n, chunks - 1)
    while stack:
        out = _parent(stack.pop(), _cv(out))
    cv, words, _counter, blen, flags = out
    return struct.pack('<8I', *compress(cv, words, 0, blen, flags | ROOT)[:8])


def hexdigest(data):
    return blake3(data).hex()
