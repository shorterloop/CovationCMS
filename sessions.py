"""Who is signed in, kept across restarts.

The browser holds a random token. Here, and in the store ('sessions'), there is only its SHA-256 fingerprint: someone who
reads the database or a backup cannot sign in with it. Reads come from memory; the store is written when someone signs in
or out, never per request.
"""
import hashlib
import sys
import threading
import time

import store

KEY = 'sessions'
_lock = threading.RLock()
_rows = None                    # fingerprint -> {'user', 'expires', 'started', 'agent', 'ip', 'safe'}


def fingerprint(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _live():
    global _rows
    if _rows is None:
        saved = store.get(KEY, {})
        with _lock:
            if _rows is None:
                _rows = {k: s for k, s in saved.items() if s.get('expires', 0) > time.time()}
    return _rows


def _save():
    for k in [k for k, s in _rows.items() if s['expires'] <= time.time()]:
        _rows.pop(k)
    try:
        store.put(KEY, dict(_rows))
    except Exception as e:                      # the database is away: the people here stay signed in until a restart
        sys.stderr.write(f'The sign-ins could not be saved: {e}\n')


def get(token):
    """The session of this token, or None when it is unknown or has expired."""
    s = _live().get(fingerprint(token)) if token else None
    return s if s and s['expires'] > time.time() else None


def start(token, session):
    with _lock:
        _live()[fingerprint(token)] = session
        _save()


def of(login):
    """[(fingerprint, session)] of one person."""
    with _lock:
        return [(k, s) for k, s in _live().items() if s['user'] == login and s['expires'] > time.time()]


def end(token):
    with _lock:
        if token and _live().pop(fingerprint(token), None):
            _save()


def end_all(login, keep='', only=''):
    """Sign a person out everywhere. keep: a token that stays. only: just the one whose fingerprint starts with this."""
    with _lock:
        gone = [k for k, _ in of(login) if not (keep and k == fingerprint(keep)) and (not only or k[:16] == only)]
        for k in gone:
            _live().pop(k)
        if gone:
            _save()
        return len(gone)


def rename(old, new):
    with _lock:
        mine = of(old)
        for _, s in mine:
            s['user'] = new
        if mine:
            _save()
