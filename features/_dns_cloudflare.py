"""Cloudflare DNS: adds the records a host asks for (CNAME, A, verification TXT) when the domain's DNS is on Cloudflare,
whatever the host. Used by features/deploy.py.

    zone      GET    /zones?name=<example.com>
    records   GET    /zones/{zone}/dns_records?name=<full name>
              POST   /zones/{zone}/dns_records {type, name, content, ttl: 1, proxied: false, comment}
              PATCH  /zones/{zone}/dns_records/{id} {content}
              DELETE /zones/{zone}/dns_records/{id}       only a record the person named and confirmed

Token: My Profile › API Tokens › Create Token › "Edit zone DNS" template (Zone › DNS › Edit), Zone Resources: the domain.
Or a sign-in (features/_cloudflare_auth.py) in place of the token.
Records this CMS makes carry MARK in their comment and are listed in made; it never changes any other record, except one the
person confirmed by name, which it replaces.
"""
import json
import time
import urllib.parse
import urllib.request

from features._deploy_http import DeployError, request

API = 'https://api.cloudflare.com/client/v4'
DOH = 'https://cloudflare-dns.com/dns-query'
MARK = 'Made by Covation Labs CMS for hosting'
EXCLUSIVE = {'CNAME'}                 # a name with a CNAME can hold nothing else
ADDRESS = {'A', 'AAAA', 'CNAME'}      # where visitors are sent: two of these for one name split them between hosts
HELP = ('In the Cloudflare dashboard: My Profile › API Tokens › Create Token › use the "Edit zone DNS" template. '
        'Permissions: Zone › DNS › Edit. Zone Resources: Include › Specific zone › your domain (or All zones).')
_ns_cache = {}


def _call(conn, method, path, body=None, **kw):
    if conn.get('_error'):
        raise DeployError(conn['_error'])
    r = request(method, (conn.get('_base') or API).rstrip('/') + path, {'Authorization': f'Bearer {conn.get("token", "")}'}, body, **kw)
    if isinstance(r, dict) and r.get('success') is False:
        raise DeployError(str(((r.get('errors') or [{}])[0]).get('message') or 'Cloudflare refused the request.')[:300])
    return r.get('result') if isinstance(r, dict) and 'result' in r else r


def on_cloudflare(apex, doh=None):
    """Does the domain's DNS live on Cloudflare? Asks a public DNS-over-HTTPS resolver for its name servers."""
    hit = _ns_cache.get(apex)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    url = f'{doh or DOH}?name={urllib.parse.quote(apex)}&type=NS'
    try:
        req = urllib.request.Request(url, headers={'Accept': 'application/dns-json', 'User-Agent': 'CovationLabsCMS-dns/1'})
        with urllib.request.urlopen(req, timeout=8) as r:
            ans = json.loads(r.read()).get('Answer') or []
        ns = [str(a.get('data', '')).rstrip('.').lower() for a in ans if a.get('type') == 2]
        yes = bool(ns) and all(n.endswith('.ns.cloudflare.com') for n in ns)
    except Exception:
        yes = None                       # unknown: say nothing rather than guess
    _ns_cache[apex] = (time.time(), yes)
    return yes


def check(conn):
    try:
        r = {} if conn.get('_signIn') else _call(conn, 'GET', '/user/tokens/verify', retries=1, timeout=20) or {}
        if r.get('status') not in (None, 'active'):
            return {'ok': False, 'error': 'The token is not active.'}
        zones = _call(conn, 'GET', '/zones?per_page=50', retries=1, timeout=20) or []
    except DeployError as e:
        return {'ok': False, 'error': str(e)}
    return {'ok': True, 'zones': sorted(z.get('name', '') for z in zones), 'error': ''}


def zone_for(conn, name):
    parts = name.split('.')
    for i in range(len(parts) - 1):
        cand = '.'.join(parts[i:])
        zs = _call(conn, 'GET', f'/zones?name={urllib.parse.quote(cand)}') or []
        if zs:
            return {'id': zs[0]['id'], 'name': zs[0]['name']}
    return None


def _same(a, b):
    return str(a or '').rstrip('.').lower() == str(b or '').rstrip('.').lower()


def apply(conn, records, made, confirmed=()):
    """Make records exist. made: {key: record id} of records this CMS made (updated in place).
    Returns {'done': [...], 'conflicts': [{id, type, name, content}], 'error': ''}: a conflict is someone else's record
    at the same name that would clash; it is replaced only when its id is in confirmed."""
    out = {'done': [], 'conflicts': [], 'error': ''}
    zones = {}
    for rec in records:
        typ, name, value = rec['type'].upper(), rec['name'].rstrip('.').lower(), str(rec['value']).rstrip('.')
        if typ not in ('CNAME', 'A', 'AAAA', 'TXT') or not name or not value:
            continue
        zone = zones.get(name)
        if zone is None:
            zone = zones[name] = zone_for(conn, name)
        if not zone:
            out['error'] = f'{name} is not in this Cloudflare account. Add the records at your DNS provider instead.'
            continue
        existing = _call(conn, 'GET', f'/zones/{zone["id"]}/dns_records?name={urllib.parse.quote(name)}&per_page=100') or []
        key = f'{typ}:{name}'
        ours = lambda r: r.get('id') in made.values() or (r.get('comment') or '') == MARK
        if any(r.get('type') == typ and _same(r.get('content'), value) for r in existing):
            out['done'].append({**rec, 'state': 'already there'})
            continue
        if typ == 'TXT':
            clash = []
        elif typ in EXCLUSIVE:
            clash = [r for r in existing if r.get('type') in ADDRESS]
        else:
            clash = [r for r in existing if r.get('type') in ('CNAME', typ)]
        mine = [r for r in clash if ours(r)]
        theirs = [r for r in clash if not ours(r)]
        blocked = [r for r in theirs if r.get('id') not in confirmed]
        if blocked:
            out['conflicts'] += [{'id': r['id'], 'type': r.get('type'), 'name': r.get('name'), 'content': r.get('content'),
                                  'for': f'{typ} {name}'} for r in blocked]
            continue
        for r in theirs:
            _call(conn, 'DELETE', f'/zones/{zone["id"]}/dns_records/{r["id"]}')
        if mine and mine[0].get('type') == typ:
            _call(conn, 'PATCH', f'/zones/{zone["id"]}/dns_records/{mine[0]["id"]}', {'content': value, 'comment': MARK})
            made[key] = mine[0]['id']
            for r in mine[1:]:
                _call(conn, 'DELETE', f'/zones/{zone["id"]}/dns_records/{r["id"]}')
            out['done'].append({**rec, 'state': 'updated'})
            continue
        for r in mine:
            _call(conn, 'DELETE', f'/zones/{zone["id"]}/dns_records/{r["id"]}')
        r = _call(conn, 'POST', f'/zones/{zone["id"]}/dns_records',
                  {'type': typ, 'name': name, 'content': value, 'ttl': 1, 'proxied': False, 'comment': MARK})
        made[key] = (r or {}).get('id', '')
        out['done'].append({**rec, 'state': 'replaced' if theirs else 'added'})
    return out
