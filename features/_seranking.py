"""SE Ranking for the SEO skills: its MCP server (https://api.seranking.com/mcp) called by the CMS with the owner's API key.

The CMS speaks MCP itself (JSON-RPC over HTTP, answers as JSON or as an event stream), with the key in the X-Api-Key
header, so nobody signs in through OAuth and the key never reaches Claude or the browser. Claude sees SE Ranking's tools as
ordinary tools of the request; when it calls one, the CMS runs it here and hands back the answer, condensed (rtk below).

Tools are sorted by what they do (the server's own annotations first, then the tool's name):
  read     reads data; Data API reads use API credits, Project API reads do not. Always allowed.
  write    creates or changes something in the SE Ranking account (a project, keywords, an audit, a position check), which
           uses plan limits or credits. Allowed only when the person ticks "Let the skill create audits, projects and
           checks in SE Ranking" for that run.
  delete   deletes something. Never offered to Claude.

rtk: answers are condensed before Claude reads them, the way rtk condenses command output: nulls and empty values go,
long text is cut, and a list longer than LIST_ROWS shows its first rows with a note saying how many more there are and
how to page through them (the run keeps the full answer; rtk_more reads further rows). Nothing is summarised or reworded.

Only the standard library. CMS_SERANKING_MCP points at another server (tests only).
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

import store

URL = os.environ.get('CMS_SERANKING_MCP') or 'https://api.seranking.com/mcp'
SECRET = 'SERANKING_API_KEY'
PROTOCOL = '2025-06-18'
TIMEOUT = 120
LIST_ROWS = 40               # rows of a long list Claude sees at first
TEXT_CHARS = 600             # longest string value kept whole
RESULT_CHARS = 14000         # longest answer Claude sees at once
TOOLS_TTL = 6 * 3600

WRITE_NAME = re.compile(r'^(?:DATA|PROJECT)_(?:create|add|update|edit|set|run|recheck|move|start|stop|cancel|rename|change|import|'
                        r'attach|detach|enable|disable|send|invite|share|unshare|restore|upload|assign|mark|toggle|save|apply|reset)', re.I)
DELETE_NAME = re.compile(r'^(?:DATA|PROJECT)_(?:delete|remove|purge|clear|unlink|revoke)', re.I)

_tools_cache = {}            # key tag -> (time, tools)
_lock = threading.Lock()


class SEError(Exception):
    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code


def key():
    return store.secret(SECRET) or ''


def connected():
    return bool(key())


def _tag(k):
    import hashlib
    return hashlib.sha256(k.encode()).hexdigest()[:12]


def _clean(msg, k=''):
    msg = str(msg or '')
    if k:
        msg = msg.replace(k, '[key]')
    return re.sub(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', '[key]', msg, flags=re.I)[:300]


def _events(raw):
    """JSON-RPC messages in an event-stream body."""
    out, data = [], []
    for line in raw.splitlines() + ['']:
        if line.startswith('data:'):
            data.append(line[5:].lstrip())
        elif not line.strip() and data:
            try:
                out.append(json.loads('\n'.join(data)))
            except ValueError:
                pass
            data = []
    return out


def _http(payload, k, session='', timeout=TIMEOUT):
    """One POST to the MCP server. Returns (message or None, session id). Raises SEError in plain words, never with the key."""
    headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream', 'X-Api-Key': k,
               'MCP-Protocol-Version': PROTOCOL, 'User-Agent': 'CovationLabsCMS-SEOSkills/1'}
    if session:
        headers['Mcp-Session-Id'] = session
    data = json.dumps(payload).encode()
    for attempt in range(3):
        req = urllib.request.Request(URL, data=data, method='POST', headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                sid = r.headers.get('Mcp-Session-Id') or session
                body = r.read().decode('utf-8', 'replace')
                if r.status == 202 or not body.strip():
                    return None, sid
                if 'text/event-stream' in (r.headers.get('Content-Type') or ''):
                    msgs = [m for m in _events(body) if isinstance(m, dict) and m.get('id') == payload.get('id')]
                    return (msgs[-1] if msgs else None), sid
                return json.loads(body), sid
        except urllib.error.HTTPError as e:
            try:
                err = json.loads(e.read() or b'{}')
            except ValueError:
                err = {}
            text = ''
            if isinstance(err, dict):
                errs = err.get('errors') if isinstance(err.get('errors'), dict) else {}
                text = str(next(iter(errs.values()), '') or err.get('error_description') or err.get('message') or err.get('error') or '')
            if e.code in (429, 500, 502, 503, 504) and attempt < 2:
                wait = e.headers.get('retry-after')
                time.sleep(min(float(wait) if wait and wait.replace('.', '', 1).isdigit() else 2 * (attempt + 1), 15))
                continue
            if e.code == 401:
                raise SEError('SE Ranking did not accept the API key. Check it in SEO skills › Connections.', 401)
            if e.code == 403:
                raise SEError('SE Ranking refused: ' + (_clean(text, k) or 'not allowed on this plan') + '.', 403)
            if e.code == 404 and session:
                raise SEError('session expired', 404)
            raise SEError(f'SE Ranking answered {e.code}: {_clean(text, k) or "error"}', e.code)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if attempt < 2:
                time.sleep(2)
                continue
            raise SEError(f'Could not reach SE Ranking: {_clean(getattr(e, "reason", e), k)}')
        except ValueError:
            raise SEError('SE Ranking sent an answer that is not JSON.')
    raise SEError('SE Ranking did not answer.')


class Session:
    """One MCP session with SE Ranking for one skill run (or one test)."""

    def __init__(self, k=None):
        self.key = k if k is not None else key()
        if not self.key:
            raise SEError('Connect SE Ranking first: SEO skills › Connections.', 400)
        self.sid, self.n = '', 0
        self.calls, self.lock = 0, threading.Lock()
        self._init()

    def _rpc(self, method, params=None, notify=False):
        with self.lock:
            self.n += 1
            payload = {'jsonrpc': '2.0', 'method': method, **({'params': params} if params is not None else {})}
            if not notify:
                payload['id'] = self.n
        try:
            msg, self.sid = _http(payload, self.key, self.sid)
        except SEError as e:
            if e.code == 404 and self.sid and method != 'initialize':
                self.sid = ''
                self._init()                       # the server forgot the session: start a new one and ask again
                msg, self.sid = _http(payload, self.key, self.sid)
            else:
                raise
        if notify:
            return None
        if not isinstance(msg, dict):
            raise SEError(f'SE Ranking sent no answer to {method}.')
        if msg.get('error'):
            raise SEError('SE Ranking: ' + _clean((msg['error'] or {}).get('message') or 'error', self.key), int((msg['error'] or {}).get('code') or 0))
        return msg.get('result') or {}

    def _init(self):
        self._rpc('initialize', {'protocolVersion': PROTOCOL, 'capabilities': {},
                                 'clientInfo': {'name': 'covation-labs-cms', 'version': '1'}})
        try:
            self._rpc('notifications/initialized', notify=True)
        except SEError:
            pass

    def tools(self):
        """Every tool the server offers: [{'name', 'description', 'inputSchema', 'annotations'}]. Cached for a while per key."""
        tag = _tag(self.key)
        with _lock:
            hit = _tools_cache.get(tag)
            if hit and time.time() - hit[0] < TOOLS_TTL:
                return hit[1]
        out, cursor = [], None
        for _ in range(30):
            r = self._rpc('tools/list', {'cursor': cursor} if cursor else {})
            out += [t for t in r.get('tools') or [] if isinstance(t, dict) and t.get('name')]
            cursor = r.get('nextCursor')
            if not cursor:
                break
        with _lock:
            _tools_cache[tag] = (time.time(), out)
        return out

    def call(self, name, args):
        """Run one tool. Returns (text, is_error)."""
        self.calls += 1
        r = self._rpc('tools/call', {'name': name, 'arguments': args or {}})
        parts = []
        for c in r.get('content') or []:
            if isinstance(c, dict) and c.get('type') == 'text':
                parts.append(str(c.get('text') or ''))
            elif isinstance(c, dict) and c.get('type') == 'resource':
                res = c.get('resource') or {}
                parts.append(str(res.get('text') or ''))
        if not parts and r.get('structuredContent') is not None:
            parts.append(json.dumps(r['structuredContent'], ensure_ascii=False))
        return '\n'.join(parts), bool(r.get('isError'))


def kind(tool):
    """'read', 'write' or 'delete' for one tool of the server."""
    name = str(tool.get('name') or '')
    a = tool.get('annotations') or {}
    if DELETE_NAME.match(name) or (a.get('destructiveHint') is True and not a.get('readOnlyHint')):
        return 'delete'
    if a.get('readOnlyHint') is True:
        return 'read'
    if WRITE_NAME.match(name) or a.get('readOnlyHint') is False:
        return 'write'
    return 'read'


def subscription(session=None):
    """The account's API units left and plan (DATA_getSubscription: no credits used). {'units', 'status', 'expires', 'raw'}."""
    s = session or Session()
    text, err = s.call('DATA_getSubscription', {})
    if err:
        raise SEError('SE Ranking: ' + _clean(text, s.key)[:200])
    try:
        obj = json.loads(text)
    except ValueError:
        obj = {}
    info = obj.get('subscription_info') if isinstance(obj, dict) and isinstance(obj.get('subscription_info'), dict) else obj if isinstance(obj, dict) else {}
    units = info.get('units_left')
    return {'units': units if isinstance(units, (int, float)) else None, 'status': str(info.get('status') or ''),
            'expires': str(info.get('expiration_date') or info.get('expires') or ''), 'raw': text[:2000]}


# ---------------------------------------------------------------- rtk: condensed answers

def _prune(v, path, longs, depth=0):
    if isinstance(v, dict):
        out = {}
        for k, x in v.items():
            if x is None or x == '' or x == [] or x == {}:
                continue
            out[k] = _prune(x, f'{path}.{k}' if path else str(k), longs, depth + 1)
        return out
    if isinstance(v, list):
        if len(v) > LIST_ROWS:
            longs.append((path or '$', len(v)))
            return [_prune(x, f'{path}[{i}]', longs, depth + 1) for i, x in enumerate(v[:LIST_ROWS])] + \
                [{'_rtk': f'{len(v) - LIST_ROWS} more rows not shown (total {len(v)}). Call rtk_more with this result id, '
                          f'path "{path or "$"}" and offset {LIST_ROWS} for more.'}]
        return [_prune(x, f'{path}[{i}]', longs, depth + 1) for i, x in enumerate(v)]
    if isinstance(v, str) and len(v) > TEXT_CHARS:
        return v[:TEXT_CHARS] + f'… [rtk: {len(v) - TEXT_CHARS} more characters]'
    return v


def condense(text, result_id=''):
    """(text Claude reads, parsed value or None). JSON is pruned and compacted; other text has its blank runs squeezed."""
    try:
        obj = json.loads(text)
    except (ValueError, TypeError):
        obj = None
    if obj is None:
        t = re.sub(r'\n{3,}', '\n\n', re.sub(r'[ \t]+', ' ', str(text or '')))
        if len(t) > RESULT_CHARS:
            t = t[:RESULT_CHARS] + f'\n[rtk: cut here, {len(t) - RESULT_CHARS} more characters]'
        return t, None
    longs = []
    small = _prune(obj, '', longs)
    out = json.dumps(small, ensure_ascii=False, separators=(',', ':'))
    if len(out) > RESULT_CHARS:
        out = out[:RESULT_CHARS] + f'… [rtk: cut at {RESULT_CHARS} characters; use rtk_more to read the lists in parts]'
    head = f'[result {result_id}] ' if result_id and longs else ''
    return head + out, obj


def path_get(obj, path):
    """The value at a path like 'data.items[3].keywords' (or '$' for the whole answer)."""
    if path in ('', '$'):
        return obj
    cur = obj
    for part in re.findall(r'[^.\[\]]+|\[\d+\]', path):
        if part.startswith('['):
            i = int(part[1:-1])
            if not isinstance(cur, list) or i >= len(cur):
                raise KeyError(path)
            cur = cur[i]
        else:
            if not isinstance(cur, dict) or part not in cur:
                raise KeyError(path)
            cur = cur[part]
    return cur


def more(obj, path, offset, limit):
    """Rows offset..offset+limit of the list at path in a kept answer, condensed the same way."""
    v = path_get(obj, path)
    if not isinstance(v, list):
        raise KeyError(path)
    limit = max(1, min(int(limit or LIST_ROWS), 200))
    offset = max(0, int(offset or 0))
    rows = v[offset:offset + limit]
    longs = []
    out = json.dumps({'path': path, 'offset': offset, 'total': len(v), 'rows': _prune(rows, path, longs)}, ensure_ascii=False, separators=(',', ':'))
    if len(out) > RESULT_CHARS:
        out = out[:RESULT_CHARS] + '… [rtk: cut; ask for fewer rows]'
    return out
