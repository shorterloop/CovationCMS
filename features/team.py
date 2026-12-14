"""Team: invite people by email with a role, a roles matrix, and an activity log.

An invite is a one-time link (/admin/invite?token=...; older /admin/invite.html links still open). Only a hash of the token is kept; it expires after
7 days and works once. The invited person sets a name and password, or continues with Google (their email is then
added with the role, so Google sign-in lets them in). Invites are the store document 'team/invites' (token hashes
only); what happened is in the core activity log (store.log, target 'team:<email>'; changes to people are logged by
the store itself as 'doc:users').
"""
import apppath  # noqa: E402  (the admin's address: /admin or ADMIN_PATH)
import clientip  # noqa: E402  (the visitor's address behind proxies: TRUST_PROXY)
import hashlib
import hmac
import html
import json
import re
import secrets
import threading
import time

INVITE_DAYS = 7
_lock = threading.RLock()
_hits = {}                     # ip -> [timestamps] for the public endpoints
_bad = {}                      # ip -> (count, locked_until) after wrong tokens
CTX = None

PERMS = {}
ROLE_PERMS = {}


# ---------------------------------------------------------------- storage

KEY = 'team/invites'


def _load():
    return {'invites': list(CTX.store.get(KEY, []) or [])}


def _save(d):
    CTX.store.put(KEY, d['invites'][-500:])


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def log(action, email, summary):
    CTX.store.log(action, 'team:' + email, summary)


def _expired(inv):
    return inv.get('expiresAt', 0) < time.time()


def _state(inv):
    if inv['status'] == 'pending' and _expired(inv):
        return 'expired'
    return inv['status']


def _public(inv):
    return {'id': inv['id'], 'email': inv['email'], 'role': inv['role'], 'message': inv.get('message', ''),
            'by': inv.get('by', ''), 'created': inv.get('created', ''), 'expires': inv.get('expires', ''),
            'status': _state(inv), 'acceptedAt': inv.get('acceptedAt', ''), 'emailed': inv.get('emailed', False),
            'emailError': inv.get('emailError', '')}


def _role_info(role):
    name, desc = CTX.ROLE_INFO.get(role, (role, ''))
    return name, desc


def _role_perms(role):
    names = set(CTX.CORE_ROLE_PERMS.get(role, set())) | CTX.features.role_perms().get(role, set())
    return sorted(CTX.all_perms()) if CTX._EVERYTHING in names else sorted(n for n in names if n in CTX.all_perms())


# ---------------------------------------------------------------- the link and the email

def _new_token(inv):
    token = secrets.token_urlsafe(32)
    inv['hash'] = _hash(token)
    inv['expiresAt'] = time.time() + INVITE_DAYS * 86400
    inv['expires'] = CTX.stamp(CTX.datetime.datetime.fromtimestamp(inv['expiresAt']))
    return token


def _link(handler, token):
    return f'{handler.base_url()}{apppath.APP}/invite?token={token}'


def _email(handler, inv, link, inviter):
    s = CTX.settings()
    site = s['siteName'] or 'the website'
    role, desc = _role_info(inv['role'])
    who = CTX.users().get(inviter, {}).get('name') or inviter
    e = html.escape
    msg = f'<p style="margin:16px 0;padding:12px 14px;background:#f4f6fb;border-radius:8px">{e(inv["message"])}</p>' if inv.get('message') else ''
    body = f"""<div style="font:15px/1.5 -apple-system,Segoe UI,Roboto,sans-serif;color:#1c2333;max-width:520px">
<p>{e(who)} invited you to edit <strong>{e(site)}</strong> as <strong>{e(role)}</strong>.</p>
<p style="color:#555">{e(desc)}</p>{msg}
<p style="margin:24px 0"><a href="{e(link)}" style="background:#445dad;color:#fff;padding:11px 18px;border-radius:6px;text-decoration:none;font-weight:600">Accept the invitation</a></p>
<p style="color:#777;font-size:13px">The link works once and expires on {e(inv['expires'][:10])}. If you did not expect this, ignore this email.</p></div>"""
    text = (f'{who} invited you to edit {site} as {role}.\n\n{inv.get("message", "")}\n\nAccept: {link}\n\n'
            f'The link works once and expires on {inv["expires"][:10]}.')
    CTX.mailer.send(inv['email'], f'You are invited to edit {site}', body, text, reply_to=inviter if '@' in inviter else None)


def _deliver(handler, inv, token, inviter):
    """Email the link when email is set up. The link itself is always returned so it can be copied."""
    link = _link(handler, token)
    inv['emailed'], inv['emailError'] = False, ''
    if CTX.mailer.status()['configured']:
        try:
            _email(handler, inv, link, inviter)
            inv['emailed'] = True
        except Exception as err:            # the invite stays valid: the link can still be copied
            inv['emailError'] = str(err)[:300]
    return link


# ---------------------------------------------------------------- admin API

def get_team(h, login):
    d = _load()
    perms = CTX.all_perms()
    roles = [{'id': r, 'name': _role_info(r)[0], 'description': _role_info(r)[1], 'perms': _role_perms(r)} for r in CTX.ROLES]
    g = CTX.config()['google']
    h.json({'invites': [_public(i) for i in reversed(d['invites']) if _state(i) in ('pending', 'expired')],
            'log': activity(), 'roles': roles, 'perms': perms, 'email': CTX.mailer.status(),
            'google': bool(g['clientId'] and g['clientSecret']), 'passwordLogin': CTX.config()['passwordLogin'],
            'you': login, 'yourRole': CTX.role_of(login)})


def activity():
    """Invitations, and people added, removed or given another role, newest first, as sentences."""
    rows = CTX.store.activity(200, target='team:*') + CTX.store.activity(200, target='doc:users')
    out = []
    for r in rows:
        when = CTX.stamp(CTX.datetime.datetime.fromtimestamp(r['time']))
        if r['target'].startswith('team:'):
            out.append({'time': when, 'who': r.get('user', ''), 'action': r.get('summary', ''), 'id': r['id']})
            continue
        before, after = r.get('before') or {}, r.get('after') or {}
        for login in sorted(set(before) | set(after)):
            b, a = before.get(login), after.get(login)
            if b == a:
                continue
            if b is None:
                text = f'added {login} as {_role_info(a.get("role"))[0]}'
            elif a is None:
                text = f'removed {login}'
            elif b.get('role') != a.get('role'):
                text = f'changed the role of {login}: {_role_info(b.get("role"))[0]} → {_role_info(a.get("role"))[0]}'
            elif b.get('hash') != a.get('hash'):
                text = f'set a password for {login}'
            else:
                continue
            out.append({'time': when, 'who': r.get('user', ''), 'action': text, 'id': r['id']})
    out.sort(key=lambda e: (e['time'], e['id']), reverse=True)
    return out[:200]


def _check_role(login, role):
    if role not in CTX.ROLES:
        raise ValueError('Choose a role')
    if role == 'owner' and CTX.role_of(login) != 'owner':
        raise ValueError('Only an owner can invite an owner')


def post_invite(h, login):
    b = h.body_json()
    email = str(b.get('email', '')).strip().lower()
    role = str(b.get('role') or 'editor')
    message = str(b.get('message') or '').strip()[:1000]
    if not re.fullmatch(r'[^@\s]{1,64}@[^@\s]+\.[a-z]{2,}', email):
        raise ValueError('Enter an email address')
    _check_role(login, role)
    if email in CTX.users():
        raise ValueError(f'{email} can already sign in. Change their role in People.')
    with _lock:
        d = _load()
        for old in d['invites']:                  # a new invite replaces an open one to the same address
            if old['email'] == email and old['status'] == 'pending':
                old['status'] = 'replaced'
        inv = {'id': secrets.token_hex(6), 'email': email, 'role': role, 'message': message, 'by': login,
               'created': CTX.stamp(), 'status': 'pending'}
        token = _new_token(inv)
        link = _deliver(h, inv, token, login)
        d['invites'].append(inv)
        _save(d)
    log('invited', email, f'invited {email} as {_role_info(role)[0]}' + (' (emailed)' if inv['emailed'] else ' (link to send)'))
    h.json({'invite': _public(inv), 'link': link})


def _find(d, iid):
    inv = next((i for i in d['invites'] if i['id'] == iid), None)
    if not inv or inv['status'] not in ('pending',):
        raise ValueError('That invitation is no longer open')
    return inv


def post_invite_resend(h, login):
    """A new link (the old one stops working), emailed again when email is set up."""
    iid = str(h.body_json().get('id', ''))
    with _lock:
        d = _load()
        inv = _find(d, iid)
        token = _new_token(inv)
        link = _deliver(h, inv, token, login)
        _save(d)
    log('invite-renewed', inv['email'], f'renewed the invitation of {inv["email"]}' + (' (emailed)' if inv['emailed'] else ''))
    h.json({'invite': _public(inv), 'link': link})


def post_invite_link(h, login):
    iid = str(h.body_json().get('id', ''))
    with _lock:
        d = _load()
        inv = _find(d, iid)
        token = _new_token(inv)
        _save(d)
    log('invite-link', inv['email'], f'made a new invitation link for {inv["email"]}')
    h.json({'invite': _public(inv), 'link': _link(h, token)})


def post_invite_revoke(h, login):
    iid = str(h.body_json().get('id', ''))
    with _lock:
        d = _load()
        inv = next((i for i in d['invites'] if i['id'] == iid), None)
        if not inv:
            raise ValueError('No such invitation')
        inv['status'] = 'revoked'
        _save(d)
    log('invite-revoked', inv['email'], f'revoked the invitation of {inv["email"]}')
    h.json({'ok': True})


ROUTES = {
    ('GET', 'team'): ('users.manage', get_team),
    ('POST', 'team/invite'): ('users.manage', post_invite),
    ('POST', 'team/invite/resend'): ('users.manage', post_invite_resend),
    ('POST', 'team/invite/link'): ('users.manage', post_invite_link),
    ('POST', 'team/invite/revoke'): ('users.manage', post_invite_revoke),
}


# ---------------------------------------------------------------- public: the invited person

def _ip(h):
    return clientip.visitor(h)


def _limited(h, limit=30, window=600):
    """At most limit public calls per window seconds from one address."""
    ip, t = _ip(h), time.time()
    with _lock:
        hits = [x for x in _hits.get(ip, []) if x > t - window]
        hits.append(t)
        _hits[ip] = hits
        count, until = _bad.get(ip, (0, 0))
    return len(hits) > limit or until > t


def _wrong(h):
    with _lock:
        count, _ = _bad.get(_ip(h), (0, 0))
        count += 1
        _bad[_ip(h)] = (count, time.time() + 600 if count >= 10 else 0)


def _answer(h, data, status=200, headers=()):
    h.json(data, status, headers=[('X-Robots-Tag', 'noindex'), ('Referrer-Policy', 'no-referrer'), *headers])


def _invite_for(token):
    if not isinstance(token, str) or not 20 <= len(token) <= 100:
        return None
    th = _hash(token)
    d = _load()
    for inv in d['invites']:
        if inv.get('hash') and hmac.compare_digest(inv['hash'], th):
            return inv
    return None


def _guard(h, method):
    if h.admin_off_here():           # invites belong to the admin: off where the owner turned the admin off
        h.send_error(404)
        return False
    if _limited(h):
        _answer(h, {'error': 'Too many tries. Wait a few minutes.'}, 429)
        return False
    if method == 'POST' and 'application/json' not in (h.headers.get('Content-Type') or ''):
        _answer(h, {'error': 'Send JSON'}, 415)          # plain HTML forms from other sites cannot send this
        return False
    return True


def _usable(h, inv):
    if not inv:
        _wrong(h)
        return 'This invitation link is not valid. Ask for a new one.'
    if inv['status'] == 'accepted':
        return 'This invitation was already used. Sign in instead.'
    if inv['status'] != 'pending':
        return 'This invitation was withdrawn. Ask for a new one.'
    if _expired(inv):
        return 'This invitation has expired. Ask for a new one.'
    return None


def public_invite(h):
    if not _guard(h, 'GET'):
        return
    token = h.query().get('token', '')
    inv = _invite_for(token)
    problem = _usable(h, inv)
    if problem:
        return _answer(h, {'error': problem}, 410 if inv else 404)
    c = CTX.config()
    role, desc = _role_info(inv['role'])
    who = CTX.users().get(inv['by'], {}).get('name') or inv['by']
    _answer(h, {'email': inv['email'], 'role': inv['role'], 'roleName': role, 'roleDescription': desc,
                'message': inv.get('message', ''), 'by': who, 'siteName': CTX.settings()['siteName'],
                'expires': inv['expires'], 'google': bool(c['google']['clientId'] and c['google']['clientSecret']),
                'password': bool(c['passwordLogin'])})


def _accept(h, how):
    b = h.body_json()
    with _lock:
        d = _load()
        inv = _invite_for(str(b.get('token', '')))
        inv = next((i for i in d['invites'] if inv and i['id'] == inv['id']), None)
        problem = _usable(h, inv)
        if problem:
            return _answer(h, {'error': problem}, 410 if inv else 404), None
        if inv['email'] in CTX.users():
            inv['status'] = 'accepted'
            _save(d)
            return _answer(h, {'error': 'You can already sign in. Use the sign-in page.'}, 409), None
        name = str(b.get('name') or '').strip()[:80]
        CTX.store.set_actor(inv['email'])          # the activity log names the person who accepted
        if how == 'password':
            if not CTX.config()['passwordLogin']:
                return _answer(h, {'error': 'This site uses Google sign-in only'}, 400), None
            password = str(b.get('password') or '')
            if len(password) < 10:
                return _answer(h, {'error': 'Use a password of at least 10 characters'}, 400), None
            if not name:
                return _answer(h, {'error': 'Enter your name'}, 400), None
            CTX.set_user(inv['email'], role=inv['role'], password=password, name=name)
        else:
            c = CTX.config()['google']
            if not (c['clientId'] and c['clientSecret']):
                return _answer(h, {'error': 'Google sign-in is not set up here'}, 400), None
            CTX.set_user(inv['email'], role=inv['role'], name=name or None)
        inv['status'] = 'accepted'
        inv['acceptedAt'] = CTX.stamp()
        inv['acceptedWith'] = how            # the hash stays, so a second use says "already used"
        _save(d)
    log('invite-accepted', inv['email'], f'accepted the invitation as {_role_info(inv["role"])[0]}, with {"Google" if how == "google" else "a password"}')
    return None, inv


def public_accept(h):
    if not _guard(h, 'POST'):
        return
    done, inv = _accept(h, 'password')
    if inv:
        _answer(h, {'ok': True, 'redirect': '/admin'}, headers=[('Set-Cookie', h.start_session(inv['email']))])


def public_google(h):
    if not _guard(h, 'POST'):
        return
    done, inv = _accept(h, 'google')
    if inv:
        _answer(h, {'ok': True, 'redirect': '/api/auth/google'})


PUBLIC = {
    ('GET', '/_team/invite'): public_invite,
    ('POST', '/_team/accept'): public_accept,
    ('POST', '/_team/google'): public_google,
}


def on_start(ctx):
    global CTX
    CTX = ctx


def on_rename_user(old, new, ctx):
    """Invites someone sent keep naming them after they change their email."""
    d = _load()
    changed = False
    for inv in d['invites']:
        if inv.get('by') == old:
            inv['by'], changed = new, True
    if changed:
        _save(d)
