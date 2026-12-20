"""Several sites for AI apps (features/mcp.py): the tools to list and create sites, and the way for every other tool to work on
another site than the first. The app stays connected to the CMS's one address. A call for another site is handed to that site's
process, which checks the person's role there and does it under their name, as if they had connected the app there.

Only for a connection that was given "Other sites", and only for the sites this person may open now.
"""
import time

import runner
from features import _mcp_auth as auth
from features import _mcp_tools as tools

F = None                            # feature.py, which knows the sites and who may open them
CREATE_WAIT = 50                    # seconds before create_site answers "still running"
CALL_SECONDS = 120                  # a publish answers by itself after 45
FIRST = '0'                         # the CMS's own site


class Reach:
    """What features/mcp.py asks about the other sites."""

    def on(self, login):
        return bool(F.SITES) and (F.manages(login) or bool(mine(login)))

    def instructions(self, login):
        return (' This CMS runs several sites. list_sites shows the ones this person can open. Every other tool works on '
                f'"{F.Main().name()}" unless you give it the id of another as "site": make sure which site the person means before you change or publish anything. '
                'Each site has its own pages, design and guidelines.' + (' create_site makes a new one, when the person asks for it.' if F.manages(login) else ''))

    def call(self, conn, wanted, name, args):
        """The answer of another site, or None when the first is meant."""
        site = find(conn['user'], wanted)
        if not site:
            return None
        if site['state'] == 'paused':
            raise tools.ToolError(f'{site["name"]} is paused. It can be started again in the admin, under Sites.')
        at = F.SITES.run.port(site['id'])
        if not at:
            raise tools.ToolError(f'{site["name"]} is starting. Try again in a moment.')
        try:
            F.enter(F.SITES, site['id'], conn['user'])                   # an account there when they have none yet, as when they open it
            return runner.tell(at, site['token'], 'panel/tool', {'login': conn['user'], 'app': conn['name'], 'tool': name, 'arguments': args,
                                                                 'scopes': [s for s in conn['scopes'] if s != 'sites']}, CALL_SECONDS)
        except runner.Failed as e:
            raise tools.ToolError(f'{site["name"]}: {e}')


def mine(login):
    return [s for s in F.SITES.reg.sites() if s['state'] in ('running', 'paused') and F.may_open(F.SITES, s['id'], login)]


def find(login, wanted):
    """The site an id or a name stands for; None for the first. One this person may not open is not there for them."""
    wanted = ' '.join(wanted.split())
    if wanted == FIRST:
        return None
    rows = mine(login)
    hits = [s for s in rows if str(s['id']) == wanted]
    if not hits:
        names = [(s['name'], s) for s in rows] + [(F.Main().name(), None)]
        hits = [s for n, s in names if n.casefold() == wanted.casefold()]
    if len(hits) != 1:
        raise tools.ToolError(f'There {"are several sites" if hits else "is no site"} called "{wanted[:60]}" here. list_sites shows every site with its id.')
    return hits[0]


def described(site):
    d = F.SITES.show(site)
    return {'id': str(d['id']), 'name': d['name'], 'state': 'paused' if d['state'] == 'paused' else d['running'], 'address': d['live'] or 'None yet. Its domain is set in its own settings.', 'admin': d['admin'],
            'last_published': d['published'] or ''}


def sites_on():
    return bool(F and F.SITES)


@tools.tool('list_sites', 'List sites', 'The sites of this CMS the person can open. Give an id as "site" to any other tool to work on that site.', scope='sites', when=sites_on)
def list_sites(s, a):
    out = {'sites': [{'id': FIRST, 'name': F.Main().name(), 'state': 'running', 'address': CTX().settings()['liveUrl'] or F.SITES.base(), 'default': True},
                     *(described(x) for x in mine(s.login))]}
    if F.manages(s.login):
        out['templates'] = F.SITES.templates()
    return out


def CTX():
    return F.CTX


@tools.tool('create_site', 'Create a site', 'Make a new, empty site in this CMS, with its own pages, design, people and database. Only when the person asks for a new site. '
            'Ask them who it is for and what it is for, unless they said so. Nothing on the other sites changes.',
            {'name': {**tools.STR, 'description': 'Its address is made from it.'}, 'audience': {**tools.STR, 'description': 'Who the site is for.'},
             'purpose': {**tools.STR, 'description': 'What the site is for.'}, 'template': {**tools.STR, 'description': 'An id from list_sites. Default: the first.'}},
            ['name', 'audience', 'purpose'], 'sites', 'sites.manage', when=sites_on)
def create_site(s, a):
    name = new_name(a['name'])
    job = s.api('POST', 'sites/sites/create', body={'template': '', **a, 'name': name})['job']
    return creation_result(s, job)


def new_name(value):
    name = ' '.join(value.split())
    if not name:
        raise tools.ToolError('Give the new site a name.')
    if name.casefold() in [n.casefold() for n in (F.Main().name(), *(x['name'] for x in F.SITES.reg.sites() if x['state'] != 'trash'))]:
        raise tools.ToolError(f'There is already a site called {name}, or it is being made. list_sites shows every site.')
    if F.SITES.needs_mysql():
        raise tools.ToolError('The CMS may not make databases yet. The person can connect a database user that may, in the admin under Sites, then Settings.')
    return name


def wait_for_job(s, job):
    until = time.time() + CREATE_WAIT
    while time.time() < until:
        j = s.api('GET', 'sites/job', {'id': job})
        if j['state'] == 'failed':
            raise tools.ToolError(j['error'])
        if j['state'] == 'done':
            return j['result']
        time.sleep(.3)
    return None


def creation_result(s, job):
    result = wait_for_job(s, job)
    if result is None:
        return {'running': True, 'note': 'Still being made. list_sites shows it when it is ready. Do not create it again.'}
    site = described(F.SITES.reg.site(result['id']))
    later = ' Its address and preview links work once the DNS of its address is set up (guide: Several sites).' if F.SITES.apart() else ''
    return {'created': True, **site, 'note': f'Work on it with site: "{site["id"]}". That works right away.{later} Visitors see it once it is published and has a domain or a host.'}


def managed(s, a):
    site = find(s.login, a['site'])
    if not site:
        raise tools.ToolError('Full backups are for managed sites. Use export_site for the primary site.')
    return site


@tools.tool('list_backups', 'List full backups', 'Backups of a managed site, newest first. No backup contents.',
            {'site': tools.SITE, **tools.PAGED}, ['site'], 'sites', 'sites.manage', when=sites_on)
def list_backups(s, a):
    site = managed(s, a)
    return {'site': str(site['id']), **tools.cut(F.SITES.list_backups(site), a)}


@tools.tool('create_backup', 'Back up a managed site', 'Make a full backup on the CMS server. Does not publish.',
            {'site': tools.SITE}, ['site'], 'sites', 'sites.manage', when=sites_on)
def create_backup(s, a):
    site = managed(s, a)
    job = s.api('POST', 'sites/site/backup', body={'id': site['id']})['job']
    result = wait_for_job(s, job)
    return {'site': str(site['id']), **(result or {'running': True, 'note': 'Check list_backups before continuing.'})}


@tools.tool('restore_backup', 'Restore a backup as a new site',
            'Only when requested. Copies a managed site backup into a separate site with a new name. Never overwrites the original.',
            {'site': tools.SITE, 'backup': tools.STR, 'name': tools.STR}, ['site', 'backup', 'name'],
            'sites', 'sites.manage', when=sites_on)
def restore_backup(s, a):
    site = managed(s, a)
    body = {'id': site['id'], 'backup': a['backup'], 'name': new_name(a['name'])}
    job = s.api('POST', 'sites/site/restore', body=body)['job']
    return creation_result(s, job)


def connect(feature):
    global F
    F = feature
    auth.SITES = Reach()
