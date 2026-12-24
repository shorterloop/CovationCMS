"""URL checks for the health audit: canonicals, the sitemap, redirects and internal links, read from what Publish wrote.

validate() returns plain issues: {id, severity, category: 'SEO', title, url, explanation, fix, items}.
CHECKS uses the health core's tuple form (category, severity, title, explanation, why, fix, how) under the same ids,
and record_into(results) records every run into its Results (features/_health_checks.py), passes included.
"""
import posixpath
import re
import urllib.parse

from features import _urls_core as core

CTX = None


def setup(ctx):
    global CTX
    CTX = ctx


CHECKS = {
    'urls.no-primary': ('seo', 'high', 'No site address for canonicals',
                        'Neither a custom domain nor a site address is set, so pages cannot name their full address.',
                        'Search engines need absolute canonical addresses and sitemap entries on one domain.',
                        'Add the custom domain (Settings > Domain) or the site address.', ''),
    'urls.canonical-missing': ('seo', 'medium', 'Published page has no canonical', 'A live, indexable page carries no canonical tag.',
                               'Without one, search engines may split ranking between /about, /about/ and addresses with parameters.',
                               'Publish again: every indexable page gets its own canonical. If it stays, the page\'s HTML may be broken.', 'auto'),
    'urls.canonical-duplicate': ('seo', 'high', 'More than one canonical', 'The published page has several canonical tags.',
                                 'Search engines ignore conflicting canonicals.', 'Publish again: duplicates are removed at publish.', 'auto'),
    'urls.canonical-domain': ('seo', 'high', 'Canonical on the wrong domain', 'The canonical names a host that is not the primary domain.',
                              'Signals go to another host (an old domain, a test environment or a preview).',
                              'Publish again so the canonical uses the primary domain.', 'auto'),
    'urls.canonical-other-site': ('seo', 'medium', 'Canonical points to another site', 'The page chose a canonical on another website.',
                                  'Search engines are asked to list the other site instead of this page.',
                                  'Keep it only if this page is a copy of that one; otherwise remove the canonical from the page.', ''),
    'urls.canonical-redirect': ('seo', 'high', 'Canonical points to a redirect', 'The canonical address redirects somewhere else.',
                                'A canonical must be the final address; a redirect weakens or cancels it.',
                                'Point the canonical at the redirect\'s destination, or remove the page\'s own canonical choice.', ''),
    'urls.canonical-404': ('seo', 'critical', 'Canonical points to a missing page', 'The canonical address does not answer (404 or 410).',
                           'Search engines drop canonicals to missing pages and may drop this page with them.',
                           'Point the canonical at a live page, or remove the page\'s own canonical choice.', ''),
    'urls.sitemap-mismatch': ('seo', 'high', 'Sitemap and canonical disagree', 'The sitemap lists an address that is not the page\'s canonical.',
                              'Sitemaps should list canonical addresses only, or search engines distrust them.', 'Publish again: the sitemap is rebuilt from the canonicals.', 'auto'),
    'urls.sitemap-noindex': ('seo', 'high', 'Noindex page in the sitemap', 'A page that asks not to be listed is in the sitemap.',
                             'Mixed signals: search engines are invited to a page that refuses to be indexed.', 'Publish again: noindex pages are left out.', 'auto'),
    'urls.sitemap-redirect': ('seo', 'medium', 'Sitemap lists a redirect or missing page', 'A sitemap address redirects or does not exist.',
                              'Search engines waste crawls and trust the sitemap less.', 'Publish again: the sitemap lists live pages only.', 'auto'),
    'urls.sitemap-duplicate': ('seo', 'medium', 'Same page twice in the sitemap', 'The sitemap lists two forms of one address.',
                               'Duplicate entries split signals between address variations.', 'Publish again.', 'auto'),
    'urls.redirect-loop': ('technical', 'critical', 'Redirect loop', 'Redirects send visitors round in a circle.',
                           'Browsers stop with an error and search engines give up on the address.', 'Remove or change one of the redirects in the loop.', ''),
    'urls.redirect-chain': ('technical', 'medium', 'Redirect chain', 'A redirect goes to an address that redirects again.',
                            'Each hop slows visitors and loses ranking signals.', 'Point the first redirect straight at the final address.', 'auto'),
    'urls.redirect-missing': ('technical', 'high', 'Redirect to a missing page', 'A redirect ends on an address with no page.',
                              'Visitors land on a 404 after the redirect.', 'Point the redirect at a live page.', ''),
    'urls.link-old': ('seo', 'low', 'Link to an old address', 'A page links to an address that now redirects.',
                      'Publish points these links at the new address, but the page itself still holds the old one.',
                      'Open the page and update the link (or change the page\'s address again with "Update links").', 'auto'),
    'urls.link-removed': ('seo', 'high', 'Link to a removed page', 'A page links to a page that was deleted or unpublished.',
                          'Visitors and crawlers hit 410 Gone (404 on some hosts).', 'Change or remove these links, or redirect the removed page to a replacement.', ''),
    'urls.absolute-wrong': ('seo', 'medium', 'Link to an old domain or test address', 'A published page links to an earlier domain, a test environment or a local address.',
                            'Visitors leave the site through a redirect, or reach a copy that is not meant to be public.', 'Publish again: such links are moved to the primary domain.', 'auto'),
    'urls.duplicate-address': ('seo', 'high', 'Two pages, one address', 'Two pages are published at the same address (for example about.html and about/index.html).',
                               'Only one can be served; the other is unreachable and confuses the registry.', 'Delete one of them or give it another address.', ''),
    'urls.case-variation': ('seo', 'low', 'Addresses differ only by capitals', 'Two page addresses differ only in upper and lower case.',
                            'Many hosts treat them as different pages; links typed in lower case miss the other one.', 'Use lower case addresses.', ''),
    'urls.indexnow-key': ('technical', 'medium', 'IndexNow key not published', 'IndexNow is on, but its key file is not on the live site.',
                          'Search engines cannot verify submissions, so changed addresses are not picked up quickly.', 'Publish once so the key file is on the primary domain.', ''),
}


def built_pages():
    out = {}
    pub = CTX.PUBLISHED
    if not pub.exists():
        return out
    for p in CTX.walk(pub, CTX.PAGE_EXT):
        rel = CTX.rel_of(p, pub)
        if core.skip_rel(rel):
            continue
        try:
            text = p.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        if core.is_stub(text[:4000]):
            continue
        out[rel] = text
    return out


def sitemap_locs():
    pub = CTX.PUBLISHED
    f = pub / 'sitemap.xml'
    if not f.is_file():
        return []
    text = CTX.read(f)
    locs = re.findall(r'<loc>\s*([^<]+?)\s*</loc>', text)
    if '<sitemapindex' in text:
        out = []
        for u in locs:
            name = urllib.parse.urlparse(u).path.lstrip('/')
            g = pub / name
            if g.is_file() and '..' not in name:
                out += re.findall(r'<loc>\s*([^<]+?)\s*</loc>', CTX.read(g))
        return out
    return locs


def validate():
    """Every URL issue on the live site. Plain dicts; see CHECKS for the wording the health core shows."""
    res = run()
    return [i for i in res['issues']]


def run():
    reg, rd = core.registry(), core.rules_doc()
    live = core.load(core.LIVE, {}) or {}
    prim = core.primary()
    primhost = core.host_of(prim)
    hosts = core.site_hosts(reg)
    pages_live = live.get('pages') or {}
    rules_live = live.get('rules') or {}
    gone = set(live.get('gone') or [])
    issues, ran = [], {}

    def record(cid, subject, failed, detail='', items=None):
        r = ran.setdefault(cid, {'ran': 0, 'failed': 0})
        r['ran'] += 1
        if not failed:
            return
        r['failed'] += 1
        cat, sev, title, explain, why, fix, how = CHECKS[cid]
        issues.append({'id': cid, 'severity': sev, 'category': 'SEO', 'title': title, 'url': subject,
                       'explanation': explain + (f' {detail}' if detail else ''), 'why': why, 'fix': fix,
                       'items': items or []})

    record('urls.no-primary', '', not prim)
    by_key = {}
    for r in reg['pages'].values():
        if r.get('key') and core.served(r):
            by_key.setdefault(r['key'], []).append(r)
    built = built_pages()
    canon_of = {}
    for rel, text in built.items():
        key = core.key_of_rel(rel)
        recs = by_key.get(key) or []
        noidx = core.robots_noindex(text)
        cans = core.canonicals(text)
        indexable = not noidx and CTX.settings().get('liveIndexing', True)
        if indexable and prim:
            record('urls.canonical-missing', key, not cans)
        if cans:
            record('urls.canonical-duplicate', key, len(cans) > 1, f'It has {len(cans)}.')
        if cans:
            c = cans[0].strip()
            canon_of[key] = c
            sp = core.split(c)
            h = sp[1] if sp and sp[0] == 'abs' else ''
            own_override = any(r.get('canonicalOverride') for r in recs)
            if h and h not in hosts:
                record('urls.canonical-other-site', key, True, f'It names {c}.')
            elif prim:
                record('urls.canonical-domain', key, bool(h) and h != primhost or not h, f'It names {c}.')
                ck = core.key_of(sp[2] if sp else c)
                if ck != key:
                    record('urls.canonical-redirect', key, ck in rules_live, f'{c} redirects.')
                    record('urls.canonical-404', key, ck not in pages_live and ck not in rules_live, f'{c} has no page.')
    seen_lower = {}
    for k in pages_live:
        seen_lower.setdefault(k.lower(), []).append(k)
    for low, ks in seen_lower.items():
        if len(ks) > 1:
            record('urls.case-variation', ks[0], True, ' and '.join(ks))
    for k, recs in by_key.items():
        files = sorted({r.get('file') for r in recs})
        record('urls.duplicate-address', k, len(files) > 1, f'{len(files)} pages use it.')
    locs = sitemap_locs()
    seen = {}
    for u in locs:
        sp = core.split(u)
        k = core.key_of(sp[2]) if sp else u
        seen.setdefault(k, []).append(u)
        if k in pages_live:
            rel_text = None
            want = canon_of.get(k)
            record('urls.sitemap-mismatch', k, bool(want) and want != u, f'Sitemap: {u}; canonical: {want}.')
            for rel, text in built.items():
                if core.key_of_rel(rel) == k:
                    rel_text = text
                    break
            record('urls.sitemap-noindex', k, CTX.settings().get('liveIndexing', True) and bool(rel_text) and core.robots_noindex(rel_text))
        else:
            record('urls.sitemap-redirect', k, True, f'{u} ' + ('redirects.' if k in rules_live else 'has no page.'))
    for k, us in seen.items():
        record('urls.sitemap-duplicate', k, len(us) > 1, ', '.join(us))
    for x in rd['rules']:
        record('urls.redirect-loop', x['from'], bool(x.get('loop')), ' → '.join(core.chain_from(rd['rules'], x['from'])[0]))
        if x.get('code') == 301 and core.internal(x.get('to')) and not x.get('loop'):
            nxt = next((y for y in rd['rules'] if y['from'] == x['to']), None)
            record('urls.redirect-chain', x['from'], bool(nxt), f'{x["from"]} → {x["to"]} → {nxt["to"] if nxt else ""}')
            if x['from'] in rules_live:
                record('urls.redirect-missing', x['from'], x['to'] not in pages_live, f'{x["to"]} has no live page.')
    old = {x['from'] for x in rd['rules'] if x.get('code') == 301}
    removed = {k for k in gone} | {x['from'] for x in rd['rules'] if x.get('code') == 410}
    for r in reg['pages'].values():
        if not core.served(r):
            removed |= set(r.get('liveKeys') or [])
    removed -= set(by_key)
    if old or removed:
        for rel, p, text in core.draft_texts():
            if core.is_stub(text):
                continue
            to_old, to_removed = [], []
            for m in re.finditer(r'<a\b[^>]*?\shref\s*=\s*(["\'])(.*?)\1', text, re.I | re.S):
                got = core.resolve_key(m.group(2), rel, hosts)
                if not got:
                    continue
                if got[2] in old and got[2] not in by_key:
                    to_old.append(got[2])
                elif got[2] in removed:
                    to_removed.append(got[2])
            addr = core.key_of_rel(rel)
            record('urls.link-old', addr, bool(to_old), 'Links to ' + ', '.join(sorted(set(to_old))[:5]) + '.', sorted(set(to_old)))
            record('urls.link-removed', addr, bool(to_removed), 'Links to ' + ', '.join(sorted(set(to_removed))[:5]) + '.', sorted(set(to_removed)))
    if prim:
        wrong_hosts = hosts - {primhost}
        for rel, text in built.items():
            bad = []
            for m in re.finditer(r'\s(?:href|src)\s*=\s*(["\'])(.*?)\1', text, re.I | re.S):
                sp = core.split(m.group(2))
                if sp and sp[0] == 'abs' and sp[1] in wrong_hosts:
                    bad.append(m.group(2))
            record('urls.absolute-wrong', core.key_of_rel(rel), bool(bad), ', '.join(sorted(set(bad))[:3]), sorted(set(bad))[:20])
    try:
        from features import seo
        k = seo.conf()['indexnow']
        if k.get('enabled') and k.get('key') and CTX.PUBLISHED.exists():
            record('urls.indexnow-key', f'/{k["key"]}.txt', not (CTX.PUBLISHED / f'{k["key"]}.txt').is_file())
    except Exception:
        pass
    order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
    issues.sort(key=lambda i: (order.get(i['severity'], 9), i['url']))
    return {'issues': issues, 'checks': ran}


def record_into(results):
    """For the health core: record every URL check (passes too) into a Results object, with its CHECKS entries."""
    try:
        from features import _health_checks as hc
        for cid, row in CHECKS.items():
            hc.CHECKS.setdefault(cid, row)
    except Exception:
        pass
    out = run()
    for cid, r in out['checks'].items():
        passes = r['ran'] - r['failed']
        for _ in range(passes):
            results.record(cid, '', [])
    for i in out['issues']:
        results.record(i['id'], i['url'], i['items'] or [i['explanation']], i['explanation'])
