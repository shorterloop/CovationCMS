"""URLs: one registry of every page's address, and everything that follows an address change, done on the server.

Each time a page is created, published, moved, renamed, deleted, unpublished or restored, or the primary domain or the
trailing-slash setting changes, the registry (features/_urls_core.py) records it and Publish brings the rest in step
(features/_urls_build.py): the canonical (one, absolute, on the primary domain), og:url, structured-data addresses,
internal links, the sitemap, 301s without chains, 410 Gone, and redirect files for the host in use.
Checks for the health audit are in features/_urls_check.py. The admin screen is admin/health/urls.js.

Takes over pages/new, pages/rename and pages/delete (same answers as before, plus what changed) and wraps
POST settings (a domain change is noticed at once).
"""
import apppath  # noqa: E402  (the admin's address: /admin or ADMIN_PATH)
import posixpath
import re
import secrets
import shutil
import sys
import threading
import traceback

from features import _urls_build as bld
from features import _urls_check as chk
from features import _urls_core as core
from features import _theme_posts as theme_posts

CTX = None


class Denied(ValueError):
    """Answered as 400 with the reason (the API turns ValueError into a message)."""


SETTINGS_DEFAULTS = {'trailingSlash': True}
HEALTH_CHECKS = chk.CHECKS
validate = chk.validate                  # for the health audit: plain issues
record_into = chk.record_into            # for the health audit: into its Results

transform_html = bld.transform_html
build = bld.build
generated = bld.generated
public_answer = bld.public_answer
after_publish = bld.after_publish


def on_start(ctx):
    global CTX
    CTX = ctx
    core.setup(ctx)
    bld.setup(ctx)
    chk.setup(ctx)
    ctx.URL_FORM = core.url_form          # server.page_url asks it for the trailing-slash form

    def first():
        try:
            core.sync()
        except Exception:
            sys.stderr.write('urls: first sync failed:\n' + traceback.format_exc())
    threading.Thread(target=first, daemon=True).start()


def on_purge(ctx):
    core._ver[0] += 1
    core.forget()
    bld.forget_live()


# ---------------------------------------------------------------- helpers

def find(reg, pid):
    r = reg['pages'].get(str(pid or ''))
    if not r:
        raise ValueError('That page is not in the registry')
    return r


def pick(reg, b):
    """The page a request names: {id}, or {file} as the Pages screen knows it."""
    if b.get('id'):
        return find(reg, b.get('id'))
    p = CTX.site_path(b.get('file'), CTX.PAGE_EXT)
    r = record_by_file(reg, CTX.rel_of(p)) if p else None
    if not r:
        raise ValueError('That page is not in the registry')
    return r


def record_by_file(reg, rel):
    for r in reg['pages'].values():
        if r.get('kind') == 'file' and r.get('file') == rel and r.get('present'):
            return r
    return None


def page_row(r, live, prim):
    hist = [{'address': h['key'], 'from': h.get('from'), 'until': h.get('until'), 'live': bool(h.get('live')), 'how': h.get('how', '')}
            for h in reversed(r.get('history') or [])]
    canon = r.get('canonicalOverride') or (r.get('url') if r.get('indexable') else '')
    return {'id': r['id'], 'kind': r.get('kind'), 'title': r.get('title') or '', 'address': r.get('key') or '',
            'path': r.get('path') or '', 'file': r.get('file') if r.get('kind') == 'file' else '', 'canonical': canon,
            'override': bool(r.get('canonicalOverride')), 'status': r.get('status'), 'pending': core.pending_of(r),
            'indexable': bool(r.get('indexable')), 'noindex': bool(r.get('noindex')), 'inSitemap': bool(r.get('inSitemap')),
            'changed': r.get('changed') or r.get('created'), 'lastmod': r.get('lastmod') or '', 'published': r.get('published') or '',
            'history': hist, 'deletedAt': r.get('deletedAt') or '', 'canMove': r.get('kind') in ('file',) + core.BLOG_COLLS and r.get('present'),
            'coll': r.get('coll') or ''}


def rule_row(x, live):
    lr = (live.get('rules') or {}).get(x['from'])
    return {'id': x['id'], 'from': x['from'], 'to': x.get('to') or '', 'code': x.get('code', 301), 'kind': x.get('kind', 'manual'),
            'live': bool(lr), 'loop': bool(x.get('loop')), 'note': x.get('note', ''), 'created': x.get('created'), 'by': x.get('by', '')}


def overview(login, rewrite=False):
    reg, rd = core.sync(user=login, rewrite=rewrite)
    live = core.load(core.LIVE, {}) or {}
    prim = core.primary()
    h = core.host()
    pages = [page_row(r, live, prim) for r in reg['pages'].values() if r.get('kind') != 'made' or r.get('liveKeys')]
    pages.sort(key=lambda p: (p['status'] == 'deleted', p['address'] != '/', p['address']))
    olds = []
    for d in reversed(reg.get('domains') or []):
        o = core.host_of(d.get('url', ''))
        if o and o != core.host_of(prim):
            olds.append({'url': d.get('url'), 'until': d.get('until'),
                         'guide': bld.OLD_DOMAIN_GUIDE.get(h, bld.OLD_DOMAIN_GUIDE['other']).format(old=o, new=prim or 'the new domain')})
    q = core.load(core.QUEUE, {'urls': []})
    return {'primary': prim, 'slash': core.slash(), 'host': h, 'hostName': core.HOST_NAMES.get(h, h), 'hostNote': bld.HOST_NOTES.get(h, '') + ('' if h == 'cms' else ' ' + bld.FALLBACK_NOTE),
            'oldDomains': olds, 'pages': pages, 'rules': [rule_row(x, live) for x in rd['rules']],
            'migrations': core.migrations()[:60], 'livePublished': live.get('time', ''), 'indexnowQueued': len(q.get('urls', [])),
            'liveIndexing': bool(CTX.settings().get('liveIndexing', True)), 'customDomain': CTX.settings().get('customDomain', '')}


def can_prod(login):
    """Taking a page off the live site (or back) publishes to production."""
    if CTX.first_env() == CTX.PROD:
        return CTX.can(login, 'publish')
    return CTX.can(login, 'promote.production') or CTX.can(login, 'publish.any')


# ---------------------------------------------------------------- changing an address

def dest_for(src_rel, to):
    """The new file for a page moved to address to, as Pages > Change address does it."""
    to = re.sub(r'[^a-z0-9/_.-]+', '-', str(to or '').strip().lower()).strip('/-')
    to = re.sub(r'\.html?$', '', to)
    if not to:
        raise ValueError('Give the page an address')
    folder_page = posixpath.basename(src_rel) == 'index.html' and src_rel != 'index.html'
    rel = to + ('/index.html' if folder_page else '.html')
    p = CTX.site_path(rel, CTX.PAGE_EXT)
    if not p:
        raise ValueError('Choose another address')
    return CTX.rel_of(p)


def blog_slug(r, to):
    from features import blog
    st = blog.settings()
    base = st['bases'][r['coll']]
    want = str(to or '').strip().strip('/')
    if '/' in want:
        head, _, last = want.rpartition('/')
        if head.strip('/') != base:
            raise ValueError(f'These live under /{base}/. Change the part after it.')
        want = last
    s = blog.slugify(want, 200)
    if not s:
        raise ValueError('Give it an address')
    if any(i['slug'] == s and i['id'] != r['item'] for i in blog.items(r['coll'])):
        raise ValueError('Another item already uses that address')
    return s, f'/{base}/{s}'


def plan(r, to, reg=None, rd=None):
    """Everything an address change does, for the confirmation dialog. Changes nothing."""
    reg = reg or core.registry()
    rd = rd or core.rules_doc()
    old = r['key']
    if r.get('kind') == 'file':
        dest = dest_for(r['file'], to)
        new = core.key_of_rel(dest)
        if (CTX.SITE / dest).exists():
            raise ValueError('A page with that address already exists')
        new_path = CTX.page_url(dest)
    elif r.get('kind') in core.BLOG_COLLS:
        dest, new = blog_slug(r, to)
        new_path = core.url_form(new + '/', new.lstrip('/') + '/index.html')
    else:
        raise ValueError('This page is made from content; change it where it is written')
    if new == old:
        raise ValueError('That is already its address')
    cur = core.current_keys(reg)
    if new in cur and cur[new] != r['id']:
        raise ValueError(f'{new} is taken by another page')
    prim = core.primary()
    was_live = old in (r.get('liveKeys') or []) or bool(r.get('liveKey'))
    keys = [old] + core.history_keys(r)
    links = core.links_to(keys, skip_rel_=r.get('file'))
    redirects = []
    if was_live:
        redirects.append({'from': old, 'to': new, 'code': 301, 'what': 'added'})
    for x in rd['rules']:
        if x.get('to') == old and x['from'] != new:
            redirects.append({'from': x['from'], 'to': new, 'code': 301, 'what': 'shortened (no chain)'})
        if x['from'] == new:
            redirects.append({'from': x['from'], 'to': x.get('to'), 'code': x.get('code'), 'what': 'removed (the page takes this address)'})
    return {'id': r['id'], 'from': old, 'to': new, 'toPath': new_path, 'dest': dest,
            'canonicalBefore': r.get('url') or '', 'canonicalAfter': (prim + new_path) if prim else '',
            'links': links, 'linkCount': sum(x['count'] for x in links), 'redirects': redirects,
            'sitemap': ({'remove': r.get('url'), 'add': prim + new_path} if r.get('inSitemap') and prim else None),
            'wasLive': was_live, 'indexable': bool(r.get('indexable')),
            'also': ['og:url and structured-data addresses (url, @id, breadcrumbs) on this page',
                     'Links to it in navigation, shared parts and blog content at publish',
                     'IndexNow is told about the old and new address after the production publish' if prim else 'Nothing is sent to IndexNow without a site address']}


def change(r, to, login, update_links=True, note=''):
    """Move a page to a new address now (it goes live with the next publish). Returns what changed."""
    with core.lock:
        reg, rd = core.registry(), core.rules_doc()
        r = find(reg, r['id'])
        p = plan(r, to, reg, rd)
        old, new = p['from'], p['to']
        files = []
        if r['kind'] == 'file':
            src, dest = CTX.SITE / r['file'], CTX.SITE / p['dest']
            with CTX.lock:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), dest)
                h = CTX.history_dir(r['file'])
                if h.exists():
                    hd = CTX.history_dir(p['dest'])
                    if hd.exists():
                        shutil.rmtree(hd)
                    shutil.move(str(h), hd)
            t = core.now()
            r['history'].append({'key': old, 'path': r.get('path', ''), 'from': r.get('since') or r.get('created'), 'until': t,
                                 'live': old in (r.get('liveKeys') or []), 'how': note or 'address changed'})
            from features import seo                      # its Search & AI record goes along
            seo.record_moved(r['file'], p['dest'])
            CTX.features.renamed_page(r['file'], p['dest'], CTX)
            theme_posts.moved(r['file'], p['dest'])           # and the post it is the page of
            r.update(file=p['dest'], key=new, path=p['toPath'], since=t, changed=t)
            core.save(core.REG, reg)
            CTX.store.log('renamed', 'file:' + p['dest'], f'Moved {old} to {new}')
        else:
            from features import blog
            blog.save_item(r['coll'], {'id': r['item'], 'slug': p['dest']}, login, note='Address changed')
        reg, rd = core.sync(user=login)
        if update_links:
            mapping = {k: new for k in [old] + core.history_keys(find(reg, r['id'])) if k != new}
            files = core.update_draft_links(mapping, login, f'link to {new}')
        m = core.add_migration({'kind': 'url', 'user': login, 'page': r['id'], 'title': r.get('title', ''), 'from': old, 'to': new,
                                'files': files, 'summary': f'{r.get("title") or old}: {old} → {new}'})
        core.log('url changed', 'urls:' + r['id'], f'{r.get("title") or old}: {old} → {new}' +
                 (f'; links updated on {len(files)} page{"s" if len(files) != 1 else ""}' if files else '') + f' ({m["id"]})')
        core.notify('url_changed', f'{old} moved to {new}', 'The old address redirects with a 301 once you publish. Links, canonical and sitemap follow.')
        return {'ok': True, 'migration': m['id'], 'from': old, 'to': new, 'path': p['dest'] if r['kind'] == 'file' else '',
                'linksUpdated': [f['file'] for f in files if not f['file'].startswith('part:')], 'partsUpdated': [f['file'][5:] for f in files if f['file'].startswith('part:')]}


# ---------------------------------------------------------------- routes

def api_overview(h, login):
    h.json(overview(login, rewrite=CTX.can(login, 'settings.manage')))


def api_checks(h, login):
    core.sync(user=login)
    out = chk.run()
    h.json({'issues': out['issues'], 'checks': {k: v for k, v in out['checks'].items()}, 'labels': {k: v[2] for k, v in chk.CHECKS.items()}})


def api_preview(h, login):
    b = h.body_json()
    reg, rd = core.sync(user=login)
    h.json(plan(pick(reg, b), b.get('to'), reg, rd))


def api_change(h, login):
    b = h.body_json()
    reg, _ = core.sync(user=login)
    h.json(change(pick(reg, b), b.get('to'), login, b.get('updateLinks', True) is not False))


def passthrough(h, login, method, body):
    h.body_json = lambda: body
    getattr(CTX.Handler, method)(h, login)


def api_pages_new(h, login):
    b = h.body_json()
    passthrough(h, login, 'post_pages_new', b)
    try:
        core.sync(user=login)
    except Exception:
        traceback.print_exc()


def api_pages_rename(h, login):
    b = h.body_json()
    src = CTX.site_path(b.get('from'), CTX.PAGE_EXT)
    if not src or not src.is_file():
        raise ValueError('Choose another address')
    reg, _ = core.sync(user=login)
    r = record_by_file(reg, CTX.rel_of(src))
    if not r:
        raise ValueError('Choose another address')
    to = str(b.get('to', ''))
    res = change(r, to, login, bool(b.get('updateLinks')))
    h.json(res)


def remove_page(r, login, replacement=''):
    """Delete a page: into the trash, out of the sitemap at the next publish; its address answers 410 Gone unless the
    owner names a replacement (then it redirects there). Links to it are listed, never removed."""
    with core.lock:
        reg = core.registry()
        r = find(reg, r['id'])
        if r.get('kind') != 'file':
            raise ValueError('Delete posts, resources and glossary terms where they are written')
        keys = [r['key']] + core.history_keys(r)
        links = core.links_to(keys, skip_rel_=r['file'])
        p = CTX.SITE / r['file']
        if not p.is_file():
            raise ValueError('No such page')
        rd = core.rules_doc()
        rule = None
        if replacement:
            rule = add_rule(rd, reg, {'from': r['key'], 'to': replacement, 'code': 301}, login, allow_page=r['id'])
        with CTX.lock:
            CTX.keep_version(p, login, 'deleted')
            theme_posts.page_deleted(r['file'])               # its post or resource in the CMS goes too
            CTX.to_trash(p, 'pages')
        trash = sorted((CTX.DATA / 'trash' / 'pages').glob('*__' + r['file'].replace('/', '__')))
        r.update(present=False, deletedAt=core.now(), deletedBy=login, trash=trash[-1].name if trash else '', changed=core.now())
        core.save(core.REG, reg)
        if rule:
            core.save(core.RULES, rd)
        core.sync(user=login)
        m = core.add_migration({'kind': 'delete', 'user': login, 'page': r['id'], 'title': r.get('title', ''), 'from': r['key'],
                                'to': replacement or '', 'summary': f'Deleted {r.get("title") or r["key"]} ({r["key"]})'
                                + (f', redirected to {replacement}' if replacement else ', answers 410 Gone once published')})
        core.log('page deleted', 'urls:' + r['id'], m['summary'] + f' ({m["id"]})')
        return {'ok': True, 'migration': m['id'], 'linksToIt': links, 'redirect': rule}


def api_pages_delete(h, login):
    b = h.body_json()
    p = CTX.site_path(b.get('path'), CTX.PAGE_EXT)
    if not p or not p.is_file():
        raise ValueError('No such page')
    reg, _ = core.sync(user=login)
    r = record_by_file(reg, CTX.rel_of(p))
    if not r:
        raise ValueError('No such page')
    h.json(remove_page(r, login, str(b.get('replacement') or '').strip()))


def api_delete_preview(h, login):
    b = h.body_json()
    reg, rd = core.sync(user=login)
    r = find(reg, b.get('id')) if b.get('id') else record_by_file(reg, CTX.rel_of(CTX.site_path(b.get('path'), CTX.PAGE_EXT) or CTX.SITE))
    if not r:
        raise ValueError('No such page')
    keys = [r['key']] + core.history_keys(r)
    h.json({'id': r['id'], 'address': r['key'], 'title': r.get('title', ''), 'live': bool(r.get('liveKey')),
            'links': core.links_to(keys, skip_rel_=r.get('file')), 'inSitemap': bool(r.get('inSitemap')),
            'redirectsToIt': [x['from'] for x in rd['rules'] if x.get('to') == r['key']]})


def api_restore(h, login):
    b = h.body_json()
    with core.lock:
        reg = core.registry()
        r = find(reg, b.get('id'))
        if r.get('present'):
            raise ValueError('This page is not deleted')
        if r.get('kind') == 'file':
            dest = CTX.SITE / r['file']
            if dest.exists():
                raise ValueError(f'Another page uses {r["key"]} now. Change its address first.')
            d = CTX.DATA / 'trash' / 'pages'
            cands = [d / r['trash']] if r.get('trash') else []
            cands += sorted(d.glob('*__' + r['file'].replace('/', '__')), reverse=True) if d.exists() else []
            src = next((c for c in cands if c.is_file()), None)
            if not src:
                raise ValueError('The deleted page is no longer in the trash')
            with CTX.lock:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), dest)
            r.update(present=True, changed=core.now())
            r.pop('deletedAt', None)
            r.pop('trash', None)
            core.save(core.REG, reg)
        elif r.get('kind') in core.BLOG_COLLS:
            entries = [e for e in CTX.store.activity(200, target=f'doc:{core_blog_key(r)}') if e.get('action') == 'deleted' and not e.get('revertedAt')]
            if not entries:
                raise ValueError('Restore it from the activity log')
            CTX.store.revert(entries[0]['id'], login)
            try:
                from features import blog
                blog.reload_key(core_blog_key(r))
            except Exception:
                pass
        else:
            raise ValueError('This page comes back when its content does')
        rd = core.rules_doc()
        dropped = [x for x in rd['rules'] if x['from'] == r['key']]
        rd['rules'] = [x for x in rd['rules'] if x['from'] != r['key']]
        core.save(core.RULES, rd)
        reg, rd = core.sync(user=login)
        m = core.add_migration({'kind': 'restore', 'user': login, 'page': r['id'], 'title': r.get('title', ''), 'from': '', 'to': r['key'],
                                'dropped': dropped, 'summary': f'Restored {r.get("title") or r["key"]} at {r["key"]}'
                                + (f'; removed {len(dropped)} redirect' if dropped else '')})
        core.log('page restored', 'urls:' + r['id'], m['summary'] + f' ({m["id"]})')
        h.json({'ok': True, 'migration': m['id'], 'removedRedirects': dropped})


def core_blog_key(r):
    from features import blog
    return blog.KEYS[r['coll']] + r['item']


def api_unpublish(h, login):
    b = h.body_json()
    if not can_prod(login):
        raise Denied('Your role cannot change the live site')
    reg, _ = core.sync(user=login)
    r = find(reg, b.get('id'))
    if r.get('unpublished') or not r.get('present'):
        raise ValueError('This page is not published')
    replacement = str(b.get('replacement') or '').strip()
    keys = [r['key']] + core.history_keys(r)
    links = core.links_to(keys, skip_rel_=r.get('file'))
    with core.lock:
        reg, rd = core.registry(), core.rules_doc()
        r = find(reg, r['id'])
        rule = add_rule(rd, reg, {'from': r['key'], 'to': replacement, 'code': 301}, login, allow_page=r['id']) if replacement else None
        if r['kind'] == 'file':
            r['unpublished'] = True
            r['changed'] = core.now()
            core.save(core.REG, reg)
            if rule:
                core.save(core.RULES, rd)
            only = [r['file']]
        elif r['kind'] in core.BLOG_COLLS:
            if rule:
                core.save(core.RULES, rd)
            from features import blog
            blog.save_item(r['coll'], {'id': r['item'], 'status': 'draft'}, login, note='Unpublished')
            only = None
        else:
            raise ValueError('This page is made from content; unpublish the content instead')
        core.sync(user=login)
    if only is None:
        from features import blog
        only = blog.paths_for([r['coll']], CTX.PROD) or [r['file']]
    from features import guidelines                     # taking a page down never waits: what may not go out yet stays behind
    stays = CTX.going_out(CTX.PROD, only)
    only = sorted(set(only) - (set(stays) - guidelines.without_held(CTX.PROD, stays))) or [r['file']]
    with guidelines.taking_down():
        entry = CTX.publish(login, f'Unpublished {r["key"]}', CTX.PROD, only=only)
    m = core.add_migration({'kind': 'unpublish', 'user': login, 'page': r['id'], 'title': r.get('title', ''), 'from': r['key'],
                            'to': replacement, 'summary': f'Unpublished {r.get("title") or r["key"]} ({r["key"]})'
                            + (f', redirected to {replacement}' if replacement else ', answers 410 Gone')})
    core.log('unpublished', 'urls:' + r['id'], m['summary'] + f' ({m["id"]})')
    core.notify('sitemap_regenerated', f'{r["key"]} left the live site', 'It answers 410 Gone and is out of the sitemap.')
    h.json({'ok': True, 'migration': m['id'], 'linksToIt': links, 'entry': entry.get('id') if isinstance(entry, dict) else None})


def republish(r, login):
    from features import guidelines
    if r['kind'] == 'file':
        guidelines.before_publish(CTX.PROD, lambda: {r['file']: {**CTX.draft_text(r['file']), 'back': True}}, CTX, False)     # before anything says it is back
    with core.lock:
        reg = core.registry()
        r = find(reg, r['id'])
        if r['kind'] == 'file':
            r.pop('unpublished', None)
            r['changed'] = core.now()
            core.save(core.REG, reg)
            only = [r['file']]
        elif r['kind'] in core.BLOG_COLLS:
            from features import blog
            blog.save_item(r['coll'], {'id': r['item'], 'status': 'published'}, login, note='Published again')
            only = None
        else:
            raise ValueError('This page comes back when its content does')
        core.sync(user=login)
    if only is None:
        from features import blog
        only = blog.paths_for([r['coll']], CTX.PROD)
    try:
        CTX.publish(login, f'Published {r["key"]} again', CTX.PROD, only=only)
    except guidelines.Held:
        with core.lock:                                  # nothing went out: it stays off the site
            if r['kind'] == 'file':
                reg = core.registry()
                find(reg, r['id'])['unpublished'] = True
                core.save(core.REG, reg)
            else:
                blog.save_item(r['coll'], {'id': r['item'], 'status': 'draft'}, login, note='Held by the site guidelines')
        raise
    m = core.add_migration({'kind': 'republish', 'user': login, 'page': r['id'], 'title': r.get('title', ''), 'from': '', 'to': r['key'],
                            'summary': f'Published {r.get("title") or r["key"]} again at {r["key"]}'})
    core.log('published', 'urls:' + r['id'], m['summary'])
    return m


def api_republish(h, login):
    if not can_prod(login):
        raise Denied('Your role cannot change the live site')
    reg, _ = core.sync(user=login)
    r = find(reg, h.body_json().get('id'))
    if not r.get('unpublished'):
        raise ValueError('This page is not unpublished')
    m = republish(r, login)
    h.json({'ok': True, 'migration': m['id']})


# ---------------------------------------------------------------- manual redirects

def clean_target(to, hosts):
    to = str(to or '').strip()
    if not to:
        raise ValueError('Where should it go? Give an address like /pricing or a full https:// address')
    if re.match(r'^https?://', to, re.I):
        sp = core.split(to)
        if sp and sp[1] in hosts:
            return core.key_of(sp[2])
        if not re.match(r'^https?://[^\s/]+\.[^\s/]+', to):
            raise ValueError('That is not a web address')
        return to
    if not to.startswith('/'):
        to = '/' + to
    return core.key_of(to)


def add_rule(rd, reg, b, login, rid=None, allow_page=None):
    """Add or edit a manual redirect. Refuses loops and a page's live address; collapses chains."""
    frm_raw = str(b.get('from') or '').strip()
    if re.match(r'^https?://', frm_raw, re.I):
        sp = core.split(frm_raw)
        frm_raw = sp[2] if sp else frm_raw
    if not frm_raw.startswith('/'):
        frm_raw = '/' + frm_raw
    frm = core.key_of(frm_raw) if (core.page_like(core.key_of(frm_raw)) or frm_raw.lower().endswith(('.html', '.htm'))) else frm_raw.split('?')[0]
    if frm == '/' and not allow_page:
        raise ValueError('The home page cannot redirect')
    if apppath.is_app(frm) or frm.startswith(('/api/', '/_')):
        raise ValueError('That address belongs to the admin or the site\'s services')
    code = int(b.get('code') or 301)
    if code not in (301, 410):
        raise ValueError('Choose a permanent redirect (301) or Gone (410)')
    cur = core.current_keys(reg)
    if frm in cur and cur[frm] != allow_page:
        raise ValueError(f'A page lives at {frm}. Change that page\'s address, or unpublish it, instead.')
    to = clean_target(b.get('to'), core.site_hosts(reg)) if code == 301 else ''
    notes = []
    if code == 301:
        if to == frm:
            raise ValueError('A redirect cannot point at itself')
        sim = [dict(x) for x in rd['rules'] if x['from'] != frm and x['id'] != rid] + [{'id': 'new', 'from': frm, 'to': to, 'code': 301}]
        path, loop = core.chain_from(sim, frm)
        if loop:
            raise ValueError('That would make a loop: ' + ' → '.join(path))
        final = path[-1]
        if final != to:
            notes.append(f'{to} already redirects to {final}, so {frm} goes straight to {final}.')
            to = final
        if core.internal(to) and to not in cur:
            live = core.load(core.LIVE, {}) or {}
            if to not in (live.get('pages') or {}):
                notes.append(f'No page lives at {to} yet.')
    existing = next((x for x in rd['rules'] if x['id'] == rid), None) if rid else None
    if rid and not existing:
        raise ValueError('That redirect no longer exists')
    clash = next((x for x in rd['rules'] if x['from'] == frm and x['id'] != rid), None)
    if clash:
        raise ValueError(f'{frm} already redirects to {clash.get("to") or "410 Gone"}. Edit that redirect instead.')
    rule = existing or {'id': 'r' + secrets.token_hex(5), 'created': core.now(), 'by': login}
    rule.update({'from': frm, 'to': to, 'code': code, 'kind': 'manual', 'note': str(b.get('note') or '')[:200], 'changed': core.now()})
    rule.pop('page', None)
    if not existing:
        rd['rules'].append(rule)
    for x in rd['rules']:
        if x is not rule and x.get('to') == frm and code == 301:
            notes.append(f'{x["from"]} now goes straight to {to} too.')
    core.collapse(rd['rules'])
    rule['notes'] = notes
    return rule


def api_redirect_save(h, login):
    b = h.body_json()
    with core.lock:
        reg, rd = core.sync(user=login)
        before = next((dict(x) for x in rd['rules'] if x['id'] == b.get('id')), None) if b.get('id') else None
        rule = add_rule(rd, reg, b, login, rid=b.get('id') or None)
        notes = rule.pop('notes', [])
        core.save(core.RULES, rd)
        core.sync(user=login)
        what = f'{rule["from"]} → {rule["to"] or "410 Gone"}'
        m = core.add_migration({'kind': 'redirect', 'user': login, 'before': before, 'after': dict(rule),
                                'summary': ('Changed redirect ' if before else 'Added redirect ') + what})
        core.log('redirect saved', 'urls:redirect', m['summary'] + f' ({m["id"]})')
    h.json({'ok': True, 'rule': rule, 'notes': notes, 'migration': m['id']})


def api_redirect_delete(h, login):
    b = h.body_json()
    with core.lock:
        reg, rd = core.registry(), core.rules_doc()
        x = next((x for x in rd['rules'] if x['id'] == b.get('id')), None)
        if not x:
            raise ValueError('That redirect no longer exists')
        rd['rules'] = [y for y in rd['rules'] if y is not x]
        if x.get('kind') == 'auto' and x.get('page') in reg['pages']:
            r = reg['pages'][x['page']]
            r['liveKeys'] = [k for k in r.get('liveKeys') or [] if k != x['from']]
            for hh in r.get('history') or []:
                if hh.get('key') == x['from']:
                    hh['live'] = False
                    hh['released'] = True
            r.setdefault('released', []).append(x['from'])
            core.save(core.REG, reg)
        core.save(core.RULES, rd)
        core.sync(user=login)
        m = core.add_migration({'kind': 'redirect', 'user': login, 'before': dict(x), 'after': None,
                                'summary': f'Removed redirect {x["from"]} → {x.get("to") or "410 Gone"}'})
        core.log('redirect removed', 'urls:redirect', m['summary'] + f' ({m["id"]})')
    h.json({'ok': True, 'migration': m['id']})


# ---------------------------------------------------------------- the trailing slash

def api_slash_preview(h, login):
    want = bool(h.body_json().get('trailingSlash'))
    reg, _ = core.sync(user=login)
    h_ = core.host()
    rows = []
    for r in reg['pages'].values():
        if not core.served(r) or r.get('key') == '/':
            continue
        rel = r.get('file') or ''
        before = r.get('path') or ''
        after = r['key'] + '/' if want else (r['key'] + '/' if rel.endswith('/index.html') and h_ in core.FOLDER_SLASH_HOSTS else r['key'])
        if before != after:
            rows.append({'address': r['key'], 'before': before, 'after': after, 'title': r.get('title', '')})
    rows.sort(key=lambda x: x['address'])
    kept = 0 if want else sum(1 for r in reg['pages'].values() if core.served(r) and (r.get('file') or '').endswith('/index.html')
                              and r.get('key') != '/' and h_ in core.FOLDER_SLASH_HOSTS)
    prim = core.primary()
    h.json({'trailingSlash': want, 'current': core.slash(), 'count': len(rows), 'sample': rows[:12],
            'keptSlash': kept, 'host': core.HOST_NAMES.get(h_, h_),
            'updates': [f'{len(rows)} canonical addresses, og:url and structured-data addresses change form',
                        f'The sitemap lists the new form{" on " + prim if prim else ""}',
                        'Internal links on every page use the new form at publish',
                        ('This server answers the other form with a 301 to the new one' if h_ == 'cms' else
                         f'{core.HOST_NAMES.get(h_, h_)}: ' + ('vercel.json sets trailingSlash' if h_ == 'vercel' else
                                                              'firebase.json sets trailingSlash' if h_ == 'firebase' else
                                                              'pages are published as about.html (served at /about) and the host sends /about/ there' if not want else
                                                              'pages are published as about/index.html (served at /about/)'))],
            'note': (f'{kept} folder pages (such as /blog/) keep their slash: {core.HOST_NAMES.get(h_, h_)} always adds one to a folder.' if kept else '')})


def api_slash(h, login):
    want = bool(h.body_json().get('trailingSlash'))
    set_setting(login, trailingSlash=want)
    h.json(overview(login))


def set_setting(login, **values):
    s = CTX.load_json(CTX.DATA / 'settings.json', {})
    s.update(values)
    CTX.save_json(CTX.DATA / 'settings.json', s)
    core.forget()
    core.sync(user=login, rewrite=True)


# ---------------------------------------------------------------- rollback

def api_rollback(h, login):
    mid = h.body_json().get('id')
    m = next((x for x in core.migrations() if x['id'] == mid), None)
    if not m:
        raise ValueError('That change is no longer in the list')
    if m.get('undone'):
        raise ValueError('That change was already undone')
    kind = m['kind']
    reg, rd = core.sync(user=login)
    out = {}
    if kind == 'url':
        r = find(reg, m['page'])
        if r.get('key') != m['to']:
            raise ValueError(f'The page has moved again since (it is at {r.get("key")}). Undo the later change first.')
        out = change(r, m['from'], login, True, note='rolled back')
    elif kind == 'slash':
        if not CTX.can(login, 'settings.manage'):
            raise Denied('Your role does not allow this')
        set_setting(login, trailingSlash=bool(m['from']))
    elif kind == 'domain':
        if not CTX.can(login, 'settings.manage'):
            raise Denied('Your role does not allow this')
        before = m.get('settings') or {}
        set_setting(login, **{k: before.get(k, '') for k in ('customDomain', 'siteUrl')})
    elif kind == 'delete':
        r = find(reg, m['page'])
        if r.get('present'):
            raise ValueError('The page is back already')
        h.body_json = lambda: {'id': r['id']}
        if m.get('to'):
            rd['rules'] = [x for x in rd['rules'] if x['from'] != m['from']]
            core.save(core.RULES, rd)
        return_restore(h, login, m)
        return
    elif kind == 'unpublish':
        if not can_prod(login):
            raise Denied('Your role cannot change the live site')
        r = find(reg, m['page'])
        if m.get('to'):
            rd['rules'] = [x for x in rd['rules'] if x['from'] != m['from']]
            core.save(core.RULES, rd)
        if r.get('unpublished'):
            republish(r, login)
    elif kind == 'redirect':
        with core.lock:
            rd = core.rules_doc()
            after, before = m.get('after'), m.get('before')
            rd['rules'] = [x for x in rd['rules'] if not (after and x['id'] == after['id'])]
            if before:
                rd['rules'].append(before)
                core.collapse(rd['rules'])
            core.save(core.RULES, rd)
            core.sync(user=login)
    else:
        raise ValueError('This change cannot be undone here')
    core.update_migration(mid, undone=core.now(), undoneBy=login)
    core.log('url rollback', 'urls:rollback', f'Undid: {m["summary"]}')
    h.json({'ok': True, **({'result': out} if out else {}), 'overview': overview(login)})


def return_restore(h, login, m):
    sent = {}
    orig = h.json
    h.json = lambda data, status=200, headers=(): sent.update(data=data)
    api_restore(h, login)
    h.json = orig
    core.update_migration(m['id'], undone=core.now(), undoneBy=login)
    core.log('url rollback', 'urls:rollback', f'Undid: {m["summary"]}')
    h.json({'ok': True, 'result': sent.get('data'), 'overview': overview(login)})


# ---------------------------------------------------------------- Settings: a domain change is noticed at once

def api_settings(h, login):
    b = h.body_json()
    passthrough(h, login, 'post_settings', b)
    try:
        core.sync(user=login, rewrite=True)
    except Exception:
        traceback.print_exc()


ROUTES = {
    ('GET', 'urls'): ('site.view', api_overview),
    ('GET', 'urls/checks'): ('site.view', api_checks),
    ('POST', 'urls/preview'): ('pages.manage', api_preview),
    ('POST', 'urls/change'): ('pages.manage', api_change),
    ('POST', 'urls/delete-preview'): ('pages.manage', api_delete_preview),
    ('POST', 'urls/restore'): ('pages.manage', api_restore),
    ('POST', 'urls/unpublish'): ('pages.manage', api_unpublish),
    ('POST', 'urls/republish'): ('pages.manage', api_republish),
    ('POST', 'urls/redirects'): ('pages.manage', api_redirect_save),
    ('POST', 'urls/redirects/delete'): ('pages.manage', api_redirect_delete),
    ('POST', 'urls/slash-preview'): ('settings.manage', api_slash_preview),
    ('POST', 'urls/slash'): ('settings.manage', api_slash),
    ('POST', 'urls/rollback'): ('pages.manage', api_rollback),
    ('POST', 'pages/new'): ('pages.manage', api_pages_new),
    ('POST', 'pages/rename'): ('pages.manage', api_pages_rename),
    ('POST', 'pages/delete'): ('pages.manage', api_pages_delete),
    ('POST', 'settings'): ('settings.manage', api_settings),
}
