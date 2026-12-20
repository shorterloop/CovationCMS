"""Several sites in one CMS: the CMS you run already is the first site, in place, and runs the others next to it.

Off until someone who manages settings turns it on (Settings > Advanced). Nothing about the first site changes then: same
process, address, database, people. Each further site is a process of its own (sites.py). Its admin is at the CMS's address,
below its own name (/harbor), or at <its name>.<the CMS's address> when that is chosen, and such a request is handed to it
(router.py). Below a path the website itself is never shown to visitors, only to people who signed in. Turned off again, the
other sites stop and the CMS is as before.

People sign in once, here. Whoever may manage settings here may open every site; others the sites chosen for them on a
site's page. The CMS tells the site who comes (panel/enter in server.py, with the secret only the two of them know) and gets
a ticket that works once, within a minute; the browser takes it to the site's address, which signs the person in.
"""
import hmac
import os
import pathlib
import re
import sys
import threading
import traceback
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.append(str(HERE))

import apppath  # noqa: E402
import clientip  # noqa: E402
import cmsconfig  # noqa: E402
import jobs  # noqa: E402
import mcptools  # noqa: E402
from features import _cloudflare_auth as cloudflare  # noqa: E402
import mysql  # noqa: E402
import registry  # noqa: E402
import router  # noqa: E402
import runner  # noqa: E402
from actions import Actions, Denied  # noqa: E402
from sites import Sites, lock_home  # noqa: E402

CTX = None
SITES, LOCK = None, None            # set while several sites are on
switching = threading.Lock()        # one turning on or off at a time
PERMS = {'sites.manage': 'Create, open, back up and delete the other sites of this CMS'}
GRANTED = ('admin', 'designer', 'editor', 'author', 'reviewer')
LOOK_SECONDS = 10                   # how often the sites are told who may no longer come


class Main:
    """The CMS's own site, for the sites next to it."""

    admin = apppath.APP

    def name(self):
        return CTX.settings()['siteName']

    def reserved(self, slug):
        """This CMS answers something else at /<slug>, so no site can be there."""
        return '/' + slug in {apppath.APP, apppath.BUILTIN, '/docs', *apppath.RESERVED}

    def taken(self, slug):
        """Also a page or folder of our own website: a new site does not go in front of it."""
        own = (CTX.SITE, CTX.PUBLISHED, CTX.FRONT)
        return self.reserved(slug) or any(d and ((d / slug).exists() or (d / f'{slug}.html').exists()) for d in own)

    def domains(self):
        s = CTX.settings()
        d = str(s.get('customDomain') or '').lower()
        own = {d, d[4:] if d.startswith('www.') else 'www.' + d} if d else set()
        return own | {str(e.get('domain')).lower() for e in s.get('environments') or [] if e.get('domain')}

    def database(self):
        cfg = CTX.db_settings()
        return {**cfg, 'tls': cfg.get('tls') or 'preferred'} if cfg else None

    def folders(self):
        own = [CTX.SITE, CTX.PUBLISHED, CTX.PREVIOUS, CTX.ENVS, CTX.DATA, folder()]
        return own if CTX.HOME == CTX.CMS else [*own, CTX.HOME]

    def tell_site(self, sites, site):
        """What a site needs to know of us: where the list of sites is, and where its people sign in."""
        below = sites.below(site)
        return {'CMS_ADMIN_PATH': below or apppath.APP, 'CMS_SHARED_ADDRESS': '1' if below else '', 'CMS_PANEL_APP': apppath.APP,
                'CMS_PANEL_HOME': f'http://127.0.0.1:{sites.port}', 'CMS_PANEL_URL': sites.base(), 'CMS_PANEL_SITE': str(site['id'])}


# ---------------------------------------------------------------- on and off

def volume():
    return next((os.environ[k] for k in cmsconfig.VOLUME_VARS if os.environ.get(k)), '')


def folder():
    """Where the other sites live: on the host's volume when there is one, else next to this site's own folders."""
    if os.environ.get('CMS_SITES_HOME'):
        return pathlib.Path(os.environ['CMS_SITES_HOME']).expanduser().resolve()
    return (pathlib.Path(volume()).expanduser() if volume() else CTX.HOME).resolve() / 'cms-sites'


def cannot():
    """Why several sites cannot be turned on here, or ''."""
    home = folder()
    if CTX.wiping_host() and not volume() and not os.environ.get('CMS_SITES_HOME'):
        return f'{CTX.wiping_host()} empties this server\'s disk on every deploy. Add a volume first: the other sites are kept there.'
    if home == CTX.CMS or CTX.CMS in home.parents:
        return 'The folder for the other sites would be inside the CMS\'s own folder, which an update replaces. Set CMS_SITES_HOME to a folder elsewhere.'
    return ''


def switch_on(wait=True, base=''):
    """Start the other sites. After a deploy the process before this one may still be stopping them: wait for it."""
    global SITES, LOCK
    home = folder()
    home.mkdir(parents=True, exist_ok=True)
    sites = Sites(home, CTX.port_of(sys.argv[1:]), Main())
    try:
        if base:
            sites.set_base(base)
        LOCK = lock_home(home)
        if not LOCK and not wait:
            raise ValueError(f'Another CMS or control panel already runs the sites in {home}')
    except ValueError:
        sites.run.ending.set()
        raise
    SITES = sites                               # from now on their addresses are theirs, though nobody answers there yet
    while not LOCK:
        if sites.run.ending.wait(1):
            return
        LOCK = lock_home(home)
    sites.start()
    threading.Thread(target=keep_up, args=(sites,), daemon=True, name='sites').start()


def switch_off():
    global SITES, LOCK
    if SITES:
        SITES.run.stop_all()
    SITES = None
    if LOCK:
        LOCK.close()
        LOCK = None


def on_start(ctx):
    global CTX
    CTX = ctx
    mcptools.connect(sys.modules[__name__])
    cloudflare.SHARING = lambda: bool(SITES)
    db = folder() / 'panel.db'
    if not db.is_file() or cannot():
        return
    reg = registry.Registry(db)
    on = reg.get('on')
    reg.db.close()
    if on:
        threading.Thread(target=_start, daemon=True, name='sites-start').start()


def _start():
    try:
        switch_on()
    except Exception:
        traceback.print_exc()


def on_stop(ctx):
    switch_off()


def keep_up(sites):
    """The other sites follow the CMS: after it was updated, each is backed up and updated, one after another, and goes back by
    itself when that fails. And whoever may no longer open a site from here loses the account they got there."""
    ending = sites.run.ending
    while any(s['state'] == 'running' and sites.run.state(s['id'])['state'] not in ('running', 'problem') for s in sites.reg.sites()):
        if ending.wait(1):
            return
    for s in sites.reg.sites():
        if ending.is_set():
            return
        if s['state'] in ('running', 'paused') and s['version'] != sites.version and sites.reg.get(f'stay:{s["id"]}') != sites.version:
            job = jobs.start(f'Updating {s["name"]}', lambda job, sid=s['id']: sites.update(job, '', sid))
            while job.state == 'running' and not ending.wait(.5):
                pass
            if job.state == 'failed':
                sites.reg.put(f'stay:{s["id"]}', sites.version)         # not again at every restart: Update is on its page
    while not ending.wait(LOOK_SECONDS):
        try:
            look_at_people(sites)
        except Exception:
            traceback.print_exc()


# ---------------------------------------------------------------- who may open which site

def manages(login):
    return CTX.can(login, 'sites.manage')


def access(sites, sid, login):
    return sites.reg.one('SELECT * FROM access WHERE site_id = ? AND email = ?', sid, login)


def may_open(sites, sid, login):
    row = access(sites, sid, login)
    return login in CTX.users() and (manages(login) or bool(row and row['given']))


def enter(sites, sid, login, change=False, **first):
    """The site makes an account for this person when they have none there, and a ticket to come in with.
    first: the audience and purpose of a new site, kept with its first account."""
    site, at = sites.reg.site(sid), sites.run.port(sid)
    if not at:
        raise runner.Failed(f'{site["name"]} is not running')
    row = access(sites, sid, login)
    role = CTX.role_of(login) if manages(login) else row['role']
    got = runner.tell(at, site['token'], 'panel/enter', {'login': login, 'name': CTX.users()[login].get('name', ''), 'role': role,
                                                         'siteName': site['name'], 'change': change, **first})
    if got.get('made') and not row:
        sites.reg.run('INSERT OR REPLACE INTO access VALUES (?, ?, ?, 0)', sid, login, role)
    return got['ticket']


def leave(sites, row):
    """Their account in the site goes, with every sign-in. An account the site made itself is not ours to take."""
    site, at = sites.reg.site(row['site_id']), sites.run.port(row['site_id'])
    if not at:
        return                                                          # paused or starting: look_at_people() does it later
    heir = next((k for k, u in CTX.users().items() if u.get('role') == 'owner' and k != row['email']), '')
    runner.tell(at, site['token'], 'panel/leave', {'login': row['email'], 'heir': heir})
    sites.reg.run('DELETE FROM access WHERE site_id = ? AND email = ?', row['site_id'], row['email'])
    sites.reg.log('', row['site_id'], f'{row["email"]} can no longer open it')


def look_at_people(sites):
    """The sites follow the people here: who may no longer come leaves, and whoever may open every site has their role there."""
    if not CTX.users():
        return                                                          # never act on people that could not be read
    for row in sites.reg.all('SELECT * FROM access'):
        sid, login = row['site_id'], row['email']
        try:
            if not may_open(sites, sid, login):
                leave(sites, row)
            elif manages(login) and (row['given'] or row['role'] != CTX.role_of(login)) and sites.run.port(sid):
                enter(sites, sid, login, change=True)
                # from now on it is because they may open every site: that ends when they no longer may
                sites.reg.run('UPDATE access SET role = ?, given = 0 WHERE site_id = ? AND email = ?', CTX.role_of(login), sid, login)
        except runner.Failed:
            pass                                                        # tried again at the next look


def on_rename_user(old, new, ctx):
    """Someone changed their own email, and nobody checked that the new one is theirs: what was given to either address ends."""
    if SITES:
        SITES.reg.run('UPDATE access SET given = 0 WHERE email IN (?, ?)', old, new)


def menu(sites, login, here):
    """The sites this person can go to, for the switcher. here: the site that asks (0: this CMS's own)."""
    if login not in CTX.users():
        return {'sites': []}
    base = sites.base()
    out = [{'name': Main().name(), 'url': '/admin' if not here else base + apppath.APP, 'current': not here}]
    for s in sites.reg.sites():
        if s['state'] == 'running' and may_open(sites, s['id'], login):
            out.append({'name': s['name'], 'url': f'{base if here else ""}/_sites/go?id={s["id"]}', 'current': s['id'] == here})
    return {'sites': out, 'all': ('/admin/sites' if not here else base + apppath.APP + '/sites') if manages(login) else ''}


# ---------------------------------------------------------------- addresses

def answer_host(h):
    """A request for another site's address goes to that site. True when answered."""
    sites = SITES
    if not sites:
        return False
    host, base = h.request_host(), sites.base_host()
    site, below, sid = sites.at(host), host.endswith('.' + base) and host != 'www.' + base, 0
    if h.customer_host():                                               # our own site's domain
        return False
    if not (site or below):
        site, to = at_our_address(sites, h)
        if not site:
            return False
        if to:
            h.redirect(to, [('Cache-Control', 'no-store')])
            return True
        sid = site['id']
    h.passed_on = True
    try:
        if not site:
            router.unknown(h)
        elif site['state'] == 'paused':
            router.paused(h)
        else:
            at = sites.run.port(site['id'])
            router.forward(h, at, sid) if at else router.starting(h)
    except (ConnectionError, TimeoutError):
        h.close_connection = True
    return True


GOOGLE = '/api/auth/google/callback'                # the one address Google knows, for every site here
FOUND = re.compile(r'/\.well-known/[a-z-]+(/.+)')    # what an AI app asks about /harbor/_mcp before it connects
FILES = re.compile(r'/(?:preview|env/[^/]+|theme-preview/[^/]+)(?=/)')


def at_our_address(sites, h):
    """(site, '') when this request to the CMS's own address is for a site below it, (site, address) when its browser has to ask
    there instead, or (None, '')."""
    u = urllib.parse.urlsplit(h.path)
    found = FOUND.fullmatch(u.path)
    site = sites.at_path(found[1] if found else u.path)
    if site:
        return site, ''
    if u.path == GOOGLE:
        state = h.query().get('state', '')
        for s in sites.reg.sites() if state else ():
            if any(hmac.compare_digest((h.cookie(f'{name}-s{s["id"]}') or '').encode(), state.encode()) for name in ('cms_state', 'cms_wm_state')):
                return sites.at_path('/' + s['slug']), ''
        return None, ''
    # A draft shown at /harbor/preview/ asks for /media/a.jpg where its own code writes that address (a script, srcset): it means
    # the draft's, not a file of the first site. Its forms and counter mean the site's own.
    ref = urllib.parse.urlsplit(h.headers.get('Referer') or '')
    site = sites.at_path(ref.path) if ref.netloc.lower() == (h.headers.get('Host') or '').lower() else None
    if not site or apppath.is_app(u.path) or u.path.startswith(('/_sites/', '/_connect/', '/_mcp', '/.well-known/')):
        return None, ''
    if any(p == u.path for _, p in CTX.features.PUBLIC):
        return site, ''
    if h.command not in ('GET', 'HEAD') or h.headers.get('Sec-Fetch-Mode') == 'navigate':
        return None, ''
    top = '/' + site['slug']
    shown = FILES.match(ref.path[len(top):])
    return site, top + (shown[0] if shown else '/preview') + u.path + ('?' + u.query if u.query else '')


def public_go(h):
    """The way into a site: from the switcher, the Sites screen, and a site's own sign-in page."""
    h.is_app = True
    sites, raw = SITES, h.query().get('id', '')
    if h.admin_off_here() or not sites:
        return h.send('Not found', 'text/plain; charset=utf-8', 404)
    sid = int(raw) if raw.isascii() and raw.isdigit() and len(raw) < 10 else 0
    login = h.user()
    if not login:
        return h.redirect(f'/admin?site={sid}')
    try:
        site = sites.reg.site(sid)
    except ValueError:
        site = None
    if not site or site['state'] not in ('running', 'paused') or not may_open(sites, sid, login):
        return router.page(h, 403, 'You cannot open this site', 'Ask the person who looks after it to add you.')
    if site['state'] == 'paused':
        return router.paused(h)
    try:
        ticket = enter(sites, sid, login)
    except runner.Failed as e:
        return router.page(h, 503, 'The site could not be opened', str(e))
    h.redirect(f'{sites.admin_url(site)}/api/auth/site?' + urllib.parse.urlencode({'ticket': ticket}))


def public_menu(h):
    """A site asks for the switcher's list for someone signed in there."""
    site = asking(h)
    if not site:
        return h.send('Not found', 'text/plain; charset=utf-8', 404)
    h.json(menu(SITES, str(h.query().get('who', '')).lower(), site['id']))


def public_cloudflare(h):
    """A site asks for the Cloudflare connection, which it gets only when it is shared (features/_cloudflare_auth.py)."""
    site = asking(h)
    if not site:
        return h.send('Not found', 'text/plain; charset=utf-8', 404)
    h.json(cloudflare.for_site() if not site['copy'] else {'shared': False})


def asking(h):
    """Which of our sites this request comes from, or None. Only they know the secret to ask with."""
    sites, token = SITES, (h.headers.get('X-CMS-Panel') or '').encode()
    if not sites or not clientip.same_computer(h):
        return None
    return next((s for s in sites.reg.sites() if hmac.compare_digest(token, s['token'].encode())), None)


PUBLIC = {('GET', '/_sites/go'): public_go, ('GET', '/_sites/menu'): public_menu, ('GET', '/_sites/cloudflare'): public_cloudflare}


# ---------------------------------------------------------------- the admin

def about_me(login, ctx):
    """What the admin needs to know to draw itself: the switcher, and the Sites screen for who may manage sites."""
    out = {'sites': bool(SITES)}
    if manages(login):
        out['modules'] = ['/admin/ee/sites/section.js']
    return out


class Call(Actions):
    """One request to the Sites screen's API, from inside the admin."""

    def __init__(self, h, login):
        self.h, self.who, self.query = h, login, h.query()
        self.body = h.body_json() if h.command == 'POST' else {}
        if not isinstance(self.body, dict):
            raise ValueError('The request could not be read')

    @property
    def sites(self):
        if not SITES:
            raise Denied('Several sites are switched off', 404)
        return SITES

    def json(self, data):
        self.h.json(data)

    def file(self, path, name):
        h = self.h
        with open(path, 'rb') as f:
            h.send_response(200)
            for k, v in h.with_app_headers([('Content-Type', 'application/zip'), ('Content-Length', str(os.fstat(f.fileno()).st_size)),
                                            ('Cache-Control', 'no-store'), ('Content-Disposition', f'attachment; filename="{name}"')]):
                h.send_header(k, v)
            h.end_headers()
            while True:
                data = f.read(1 << 18)
                if not data:
                    break
                h.wfile.write(data)

    # ---- on and off
    def get_state(self):
        if not SITES:
            base = urllib.parse.urlsplit(self.h.base_url())
            host = 'localhost' if base.hostname in clientip.LOCAL else base.hostname
            return self.json({'on': False, 'cannot': cannot(), 'base': f'{base.scheme}://{host}' + (f':{base.port}' if base.port else '')})
        s = CTX.settings()
        self.json({**self.overview(), 'on': True, 'main': {'name': s['siteName'], 'live': s['liveUrl'] or self.sites.base(),
                                                            'published': next((e.get('time') for e in CTX.publish_log() if (e.get('env') or CTX.PROD) == CTX.PROD), None)}})

    def post_on(self):
        if cannot():
            raise ValueError(cannot())
        with switching:
            if not SITES:
                switch_on(wait=False, base=self.text('base'))
                SITES.reg.put('on', True)
                if SITES.needs_mysql():
                    SITES.use_own_mysql()
                SITES.reg.log(self.who, None, 'Switched several sites on')
        self.json({})

    def post_off(self):
        with switching:
            self.sites.reg.put('on', False)
            self.sites.reg.log(self.who, None, 'Switched several sites off')
            self.job('Stopping the other sites', lambda job: switch_off())

    def get_job(self):
        """Also while the sites are off: turning them off is a job too."""
        j = jobs.get(self.query.get('id', ''))
        if not j:
            raise Denied('It was interrupted by a restart. Look at the site to see how far it came.', 404)
        self.json({k: v for k, v in j.public().items() if k != 'log'})

    def get_settings(self):
        self.json(self.settings_shown())

    # ---- a new site belongs to who makes it: no setup link to send
    def post_sites_create(self):
        sites, who, name, template = self.sites, self.who, self.text('name'), self.text('template')
        about = {k: self.text(k).strip()[:1500] for k in ('audience', 'purpose')}
        if not all(about.values()):
            raise ValueError('Say who the site is for and what it is for')

        def run(job):
            made = sites.create(job, who, name, template)
            enter(sites, made['id'], who, **about)
            return made
        self.job('Creating the site', run)

    # ---- who may open it from here
    def get_site(self):
        sites = self.sites
        site = sites.show(sites.reg.site(self.sid()), full=True)
        rows = {r['email']: r for r in sites.reg.all('SELECT * FROM access WHERE site_id = ?', site['id'])}
        site['access'] = [{'login': k, 'name': u.get('name', ''), 'all': manages(k), 'role': rows[k]['role'] if k in rows and rows[k]['given'] else ''}
                          for k, u in sorted(CTX.users().items())]
        site['roles'] = [[r, CTX.ROLE_INFO[r][0]] for r in GRANTED]
        self.json(site)

    def post_site_access(self):
        sites, sid, login, role = self.sites, self.sid(), self.text('login').strip().lower(), self.text('role')
        if login not in CTX.users():
            raise ValueError('Add them under People first')
        if manages(login):
            raise ValueError('They may open every site already')
        if role and role not in GRANTED:
            raise ValueError('Choose a role')
        before = access(sites, sid, login)
        if role:
            sites.reg.run('INSERT OR REPLACE INTO access VALUES (?, ?, ?, 1)', sid, login, role)
            try:
                enter(sites, sid, login, change=True)
            except runner.Failed:
                sites.reg.run('DELETE FROM access WHERE site_id = ? AND email = ?', sid, login)
                if before:
                    sites.reg.run('INSERT INTO access VALUES (?, ?, ?, ?)', sid, login, before['role'], before['given'])
                raise
            sites.reg.log(self.who, sid, f'{login} can open it as {CTX.ROLE_INFO[role][0].lower()}')
        elif before:
            sites.reg.run('UPDATE access SET given = 0 WHERE site_id = ? AND email = ?', sid, login)
            leave(sites, before)
        self.json({})


def _route(method, name):
    def run(h, login):
        try:
            getattr(Call(h, login), f'{method.lower()}_{name.replace("/", "_").replace("-", "_")}')()
        except Denied as e:
            h.fail(str(e), e.status)
        except (TypeError, runner.Failed, mysql.Error) as e:
            h.fail(str(e))
    return run


def _menu(h, login):
    h.json(menu(SITES, login, 0) if SITES else {'sites': []})


ROUTES = {(m, 'sites/' + r): ('sites.manage', _route(m, r)) for m, r in (
    ('GET', 'state'), ('GET', 'site'), ('GET', 'job'), ('GET', 'settings'), ('GET', 'backup/download'), ('POST', 'on'), ('POST', 'off'),
    ('POST', 'sites/create'), ('POST', 'sites/bring-in'), ('POST', 'sites/update'), ('POST', 'site/restore'), ('POST', 'site/backup'),
    ('POST', 'site/pause'), ('POST', 'site/start'), ('POST', 'site/restart'), ('POST', 'site/main'), ('POST', 'site/undelete'),
    ('POST', 'site/update'), ('POST', 'site/rename'), ('POST', 'site/delete'), ('POST', 'site/purge'), ('POST', 'site/access'),
    ('POST', 'backup/delete'), ('POST', 'settings/address'), ('POST', 'settings/apart'), ('POST', 'settings/database'))}
ROUTES[('GET', 'sites/menu')] = ('site.view', _menu)
