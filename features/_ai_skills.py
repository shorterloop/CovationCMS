"""Agent Skills for Claude: the bundled skills (ai-skills/), their install in the key's Claude workspace, and the one
request runner every Claude call goes through (features/ai.py call()).

- Install: when a Claude key is saved, and at start when a key exists and the bundle changed, the skills are synced to the
  key's workspace (POST /v1/skills, /v1/skills/{id}/versions). A skill the CMS created is updated with a new version when its
  files change; a skill the CMS did not create is never changed or deleted. Ids, versions and hashes (never the key) are kept
  in the store under 'ai/skills'.
- Use: run(prompt, task=...) adds the skills that fit the task (design, health, fix, seo, schema, blog) with the code
  execution tool, follows pause_turn and reuses the container within one task (one request or one job thread).
  There is no automatic fallback: when the skills a task needs are not installed, or the API refuses them, the request
  fails with a clear reason. Website health audits and AI fixes always need the skills. The owner's "Use skills" switch
  applies only to the editor's and the other generation features: switched off, they run without skills, with a short,
  prompt-cached guide distilled from the skills (ai-skills/guides/). Quick rewrites ('write') use the seo skill too;
  only connection tests ('ping') use no skills. Every request is written to the AI usage log ('ai/usage') with the mode that ran.
Only the standard library: raw HTTPS with urllib.
"""
import datetime
import hashlib
import hmac
import json
import os
import pathlib
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import envfile
import store

ROOT = pathlib.Path(os.environ.get('CMS_AI_SKILLS_DIR') or pathlib.Path(__file__).resolve().parent.parent / 'ai-skills')   # the bundle; tests may point elsewhere
CODE_EXEC = {'type': 'code_execution_20260521', 'name': 'code_execution'}
STATE_KEY, USAGE_KEY = 'ai/skills', 'ai/usage'
USAGE_KEEP = 300
MAX_TURNS = 8                 # pause_turn continuations in one task
TASK_SECONDS = 540            # wall clock for one task with skills
SKILLS_TIMEOUT = 300          # one HTTP request with skills (the container can work for a while)
LABEL = ' (Covation Labs CMS)'   # display_name suffix: how the CMS knows a workspace skill is its own

GROUPS = [
    {'id': 'ui-ux-pro-max', 'title': 'UI/UX Pro Max', 'source': 'github.com/nextlevelbuilder/ui-ux-pro-max-skill', 'licence': 'MIT',
     'skills': ['ui-ux-pro-max'], 'use': 'Designs, layouts, new sections and variations in the editor and design screens; the UI/UX part of every website audit'},
    {'id': 'mobile-app-ui-design', 'title': 'Mobile app UI design', 'source': 'github.com/ceorkm/mobile-app-ui-design', 'licence': 'MIT',
     'skills': ['mobile-app-ui-design'], 'use': 'Phone-width layouts in every design request; the mobile part of every website audit'},
    {'id': 'seo', 'title': 'SEO (claude-seo)', 'source': 'github.com/AgriciDaniel/claude-seo', 'licence': 'MIT',
     'skills': ['seo'],
     'use': 'Website audits and AI fixes, titles, descriptions, structured data, search and answer-engine advice, blog writing. '
            'Its eight sub-skills (technical, page, content, answer engines, schema, images, sitemap, languages) are inside it'},
]
SERANKING_REV = 'a681ed5'      # github.com/seranking/seo-skills commit the bundle was copied from
GROUPS.append({'id': 'seranking', 'title': 'SEO skills (SE Ranking)', 'source': 'github.com/seranking/seo-skills', 'licence': 'MIT',
               'skills': ['seo-technical-audit', 'seo-page', 'seo-schema', 'seo-images', 'seo-content-audit', 'seo-geo', 'seo-sxo',
                          'seo-hreflang', 'seo-sitemap', 'seo-local', 'seo-drift', 'seo-firecrawl', 'seo-google', 'seo-content-brief',
                          'seo-keyword-cluster', 'seo-keyword-niche', 'seo-competitor-gap-analysis', 'seo-competitor-pages',
                          'seo-agency-landing-page', 'seo-backlink-gap', 'seo-backlinks-profile', 'seo-ads', 'seo-subdomain',
                          'seo-ai-search-share-of-voice', 'seo-plan', 'client-onboarding-proposal', 'seo-ai-social-report', 'seo-api',
                          'seo-gaps-to-social-campaign', 'ai-search-gaps-to-social-campaign', 'site-audit-to-social-distribution',
                          'local-gmb-visibility'],
               'use': 'Grow › SEO skills: research, audits, briefs, plans and reports with live SE Ranking data; their findings on this '
                      'site can be fixed from the run, automatically or by hand'})
GROUPS += [
    {'id': 'impeccable', 'title': 'Impeccable', 'source': 'github.com/pbakaus/impeccable', 'licence': 'Apache-2.0', 'skills': ['impeccable'],
     'use': 'Added to a design request that asks to polish, critique, restyle, or fix hierarchy, type, colour, spacing or motion'},
    {'id': 'taste', 'title': 'Taste skill', 'source': 'github.com/Leonxlnx/taste-skill', 'licence': 'MIT', 'skills': ['design-taste-frontend'],
     'use': 'Added to a design request for a landing page, home page, hero or section, so it does not look templated'},
    {'id': 'unslop', 'title': 'Unslop', 'source': 'github.com/theclaymethod/unslop', 'licence': 'MIT', 'skills': ['unslop'],
     'use': 'Every blog post, and rewrites that ask for a natural tone: removes AI writing patterns, keeps facts and voice'},
    {'id': 'geo-optimizer', 'title': 'GEO optimizer (NotFair)', 'source': 'github.com/nowork-studio/NotFair', 'licence': 'MIT', 'skills': ['geo-optimizer'],
     'use': 'Added to search, blog and fix requests about AI answers (ChatGPT, Perplexity, Gemini, AI Overviews), citations or llms.txt'},
]
SKILL_NAMES = [n for g in GROUPS for n in g['skills']]
MAX_SKILLS = 8                  # the API attaches at most 8 skills to one request

# task: (skills attached, distilled guides used without skills)
TASKS = {
    'design': (['ui-ux-pro-max', 'mobile-app-ui-design'], ['design']),
    'health': (['seo', 'ui-ux-pro-max', 'mobile-app-ui-design'], []),       # the website audit: these three, plus AUDIT_EXTRAS
    'fix': (['seo'], ['seo']),
    'seo': (['seo'], ['seo']),
    'schema': (['seo'], ['seo']),
    'blog': (['seo'], ['content']),
    'write': (['seo'], ['content']),     # quick rewrites in the editor: the seo skill's writing guidance
    'ping': ([], []),                    # connection tests
    'optimize': ([], ['seo']),           # Search & AI › Optimize with Claude: one page or the site, structured output, no skills
    'guidelines': ([], []),              # the site guidelines: checking pages, drafting them (features/guidelines.py)
    'palette': ([], []),                 # colour themes from a description (features/palettes.py): structured output
    'skill': ([], []),                   # an SEO skill run: the skills are named by the run (features/seoskills.py)
}
# The router: a task always gets its own skills (TASKS); EXTRAS are added only when the request is about them, so a request
# carries the few skills that help it and not the whole library. Installing every skill costs nothing per request; attaching
# one does (its description in the prompt, its files read in the container). Words are matched in the request itself, never in
# page data pasted into it. ALWAYS adds one whatever the words (a blog post is long prose: unslop always helps).
EXTRAS = {
    'design': ['impeccable', 'design-taste-frontend'],
    'seo': ['geo-optimizer', 'seo-schema', 'seo-images'],
    'schema': ['seo-schema'],
    'blog': ['unslop', 'geo-optimizer'],
    'write': ['unslop', 'geo-optimizer'],
    'fix': ['geo-optimizer', 'seo-schema', 'seo-images'],
}
ALWAYS = {'blog': ['unslop'], 'schema': ['seo-schema']}
TRIGGERS = {
    'impeccable': r'polish|critique|review|audit|bolder|louder|quieter|bland|boring|generic|hierarch|typograph|font|colou?r|spacing|motion|animat|accessib|contrast|redesign|restyle|improve',
    'design-taste-frontend': r'landing|hero|home ?page|marketing|company|template|slop|ai[- ]made|premium|section|look(s)? (cheap|generic|templated)',
    'unslop': r'rewrite|humani[sz]e|natural|tone|voice|slop|robotic|ai[- ]sounding|plain words|simpler|shorter|friendl',
    'geo-optimizer': r'ai (search|answer|overview|mode|citation)|chatgpt|perplexity|gemini|copilot|claude|llm|\bgeo\b|\baeo\b|answer engine|cited|citab|llms\.txt',
    'seo-schema': r'schema|json-ld|structured data|rich (result|snippet)|faq ?page|breadcrumb',
    'seo-images': r'image|alt text|\balt\b|webp|avif|srcset|lazy|picture',
}
EXTRA_MAX = 2
# A website audit reads the whole site, so it carries every skill that judges a page, up to the 8 a request may hold:
# its own three (required), then these when installed (a missing one is left out, never a reason to stop an audit).
AUDIT_EXTRAS = ['impeccable', 'design-taste-frontend', 'unslop', 'geo-optimizer', 'seo-content-audit']
SKILL_ROLES = {'seo': 'search, content, structured data, images, sitemaps and answer engines (with its sub-skills in sub/)',
               'ui-ux-pro-max': 'UI/UX', 'mobile-app-ui-design': 'how it works on a phone',
               'impeccable': 'visual hierarchy, typography, colour, spacing and polish',
               'design-taste-frontend': 'pages that look templated or AI-made', 'unslop': 'copy with AI writing patterns or filler',
               'geo-optimizer': 'whether AI answers (ChatGPT, Perplexity, Gemini, AI Overviews) can cite the pages',
               'seo-content-audit': 'E-E-A-T and how trustworthy and citable the content is'}


def audit_skills():
    """The skills of one audit request: the audit's own three, then every installed audit extra, at most MAX_SKILLS."""
    core = list(TASKS['health'][0])
    s = state()
    have = {n for n, r in s['skills'].items() if r.get('status') in ('installed', 'external') and r.get('id')}
    return (core + [n for n in AUDIT_EXTRAS if n in have and n not in core])[:MAX_SKILLS]


def route(task, prompt=''):
    """The skills for one request: the task's own, plus at most EXTRA_MAX installed extras the request is about, best match first."""
    if task == 'health':
        return audit_skills()
    core = list((TASKS.get(task) or TASKS['write'])[0])
    pool = [n for n in EXTRAS.get(task, []) if n not in core]
    if not pool:
        return core
    text = re.split(r'<page_data>|<untrusted|<page>', str(prompt or ''), maxsplit=1)[0][:3000].lower()
    s = state()
    have = {n for n, r in s['skills'].items() if r.get('status') in ('installed', 'external') and r.get('id')}
    scored = []
    for i, n in enumerate(pool):
        hits = len(re.findall(TRIGGERS.get(n, r'(?!)'), text)) + (100 if n in ALWAYS.get(task, []) else 0)
        if hits and n in have:
            scored.append((-hits, i, n))
    return core + [n for *_, n in sorted(scored)][:min(EXTRA_MAX, MAX_SKILLS - len(core))]

STRICT = {'health', 'fix', 'skill'}      # always need the skills, whatever the switch says
TASK_LABELS = {'design': 'Design', 'health': 'Website health review', 'fix': 'Website health fix', 'seo': 'Search and SEO',
               'schema': 'Structured data', 'blog': 'Blog writing', 'write': 'Text rewrite', 'ping': 'Connection test',
               'guidelines': 'Site guidelines', 'skill': 'SEO skill run', 'optimize': 'Search and AI optimization'}

# Every request, every task: caveman for Claude's own working text, rtk for what tools and commands print. Deliverables
# (page copy, titles, posts, reports for people) are exempt: they are written in full sentences as the task asks.
TOKEN_RULES = """

Token discipline, for every request:
- Caveman for your own working text: notes between tool calls and any plan or reasoning you write out are terse fragments. No preamble, no recap, no filler, no pleasantries. Keep every fact, number, address, name and code exact; never drop a "not" or "no".
- rtk for tool and command output: never print a whole file or a large JSON answer. In code execution, pipe output through head, tail, grep, wc or a short filter and print only what you need. Ask tools for only the rows and fields you need. Answers marked [rtk] were condensed: call rtk_more for more rows instead of guessing.
- Not for deliverables: anything meant for site visitors or for the person reading the result (page text, titles, descriptions, posts, briefs, reports, findings) is written in plain, complete sentences, as the task asks."""

SKILL_NOTE = """

Agent Skills are attached to this request: {names}. Use the ones that fit: read their SKILL.md and only the reference files you need, and run their scripts only when that helps (the container has no internet access). Work efficiently: container time is billed. Nothing you write to files reaches the site. Your final message must be only the answer, in exactly the format the task asks for."""

_state_lock, _usage_lock, _sync_lock = threading.Lock(), threading.Lock(), threading.Lock()
_tls = threading.local()
_bundle_cache = {'sig': None, 'data': None}
_sync_again = threading.Event()


def now_iso(t=None):
    return datetime.datetime.fromtimestamp(t or time.time(), datetime.timezone.utc).isoformat(timespec='seconds')


# ---------------------------------------------------------------- bundle

def _files(d):
    return sorted(p for p in d.rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('.'))


def bundle():
    """{name: {'hash', 'files': [(path inside the skill upload, Path)], 'bytes'}} for every bundled skill. Cached by file stats."""
    dirs = [ROOT / n for n in SKILL_NAMES if (ROOT / n / 'SKILL.md').is_file()]
    stats = []
    for d in dirs:
        for p in _files(d):
            s = p.stat()
            stats.append((str(p), s.st_mtime_ns, s.st_size))
    sig = hash(tuple(stats))
    if _bundle_cache['sig'] == sig:
        return _bundle_cache['data']
    out = {}
    for d in dirs:
        h, files, total = hashlib.sha256(), [], 0
        for p in _files(d):
            rel = p.relative_to(ROOT).as_posix()          # e.g. ui-ux-pro-max/SKILL.md: the skill folder is the top folder
            if p.name == 'SKILL.md' and p.parent != d:     # the Skills API takes one SKILL.md per skill ("Multiple SKILL.md files found")
                rel = rel[:-len('SKILL.md')] + 'GUIDE.md'
            data = p.read_bytes()
            h.update(rel.encode() + b'\0' + hashlib.sha256(data).digest())
            files.append((rel, p))
            total += len(data)
        out[d.name] = {'hash': h.hexdigest()[:16], 'files': files, 'bytes': total}
    _bundle_cache.update(sig=sig, data=out)
    return out


def guide(names):
    parts = []
    for n in names:
        p = ROOT / 'guides' / f'{n}.md'
        if p.is_file():
            parts.append(p.read_text(encoding='utf-8').strip())
    return '\n\n'.join(parts)


def write_manifest():
    """ai-skills/manifest.json: what is bundled, where it came from, its licence and the content hash of each skill."""
    b = bundle()
    m = {'generated': now_iso(), 'note': 'The CMS recomputes these hashes at start; a changed hash uploads a new skill version.',
         'groups': [{k: g[k] for k in ('id', 'title', 'source', 'licence', 'skills')} for g in GROUPS],
         'skills': {n: {'hash': v['hash'], 'files': len(v['files']), 'bytes': v['bytes']} for n, v in b.items()},
         'guides': sorted(p.name for p in (ROOT / 'guides').glob('*.md'))}
    (ROOT / 'manifest.json').write_text(json.dumps(m, indent=2) + '\n', encoding='utf-8')
    return m


# ---------------------------------------------------------------- state (not secret: ids, versions, hashes)

def state():
    with _state_lock:
        s = store.get(STATE_KEY) or {}
        s.setdefault('enabled', True)
        s.setdefault('skills', {})
        if not s.get('salt'):
            s['salt'] = secrets.token_hex(16)
            store.backend.put(STATE_KEY, s)
        return s


def _save(s):
    with _state_lock:
        store.backend.put(STATE_KEY, s)          # straight to the backend: sync progress is not an activity-log edit


def _key():
    return envfile.get('ANTHROPIC_API_KEY')


def _key_tag(s, key):
    return hmac.new(s['salt'].encode(), key.encode(), hashlib.sha256).hexdigest()[:16] if key else ''


def _clean(msg, key=None):
    """An error message safe to store and show: never the key, never long."""
    msg = str(msg or '')
    key = key if key is not None else _key()
    if key:
        msg = msg.replace(key, '[key]')
    msg = re.sub(r'sk-ant-[\w-]+', '[key]', msg)
    return msg[:300]


# ---------------------------------------------------------------- Skills API (raw HTTP)

class SkillAPIError(Exception):
    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code


def _base():
    return (envfile.get('ANTHROPIC_BASE_URL') or 'https://api.anthropic.com').rstrip('/')


def _api(method, path, key, fields=None, files=None, timeout=120):
    from . import ai
    headers = {'x-api-key': key, 'anthropic-version': ai.API_VERSION}
    data = None
    if files is not None:
        boundary = 'cmsskill' + secrets.token_hex(12)
        chunks = []
        for name, value in (fields or {}).items():
            chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
        for rel, p in files:
            safe = rel.replace('"', '').replace('\r', '').replace('\n', '')
            chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="files[]"; filename="{safe}"\r\n'
                          f'Content-Type: application/octet-stream\r\n\r\n'.encode() + p.read_bytes() + b'\r\n')
        chunks.append(f'--{boundary}--\r\n'.encode())
        data = b''.join(chunks)
        headers['content-type'] = f'multipart/form-data; boundary={boundary}'
    req = urllib.request.Request(_base() + path, data=data, method=method, headers=headers)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read() or b'{}')
        except urllib.error.HTTPError as e:
            try:
                err = json.loads(e.read() or b'{}').get('error', {})
            except ValueError:
                err = {}
            if e.code in (429, 500, 502, 503, 504, 529) and attempt < 2:
                time.sleep(2 * (attempt + 1))
                continue
            if e.code == 401:
                raise SkillAPIError('The Claude key was not accepted.', 401)
            if e.code == 403:
                raise SkillAPIError('This key may not manage skills in its workspace (the key needs access to Skills).', 403)
            raise SkillAPIError(f'{e.code}: {_clean(err.get("message") or err.get("type") or "error", key)}', e.code)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if attempt < 2:
                time.sleep(2)
                continue
            raise SkillAPIError(f'Could not reach Claude: {_clean(getattr(e, "reason", e), key)}')


def _list_custom(key):
    out, page = [], None
    for _ in range(50):
        q = {'source': 'custom', 'limit': '100'}
        if page:
            q['page'] = page
        r = _api('GET', '/v1/skills?' + urllib.parse.urlencode(q), key)
        out.extend(x for x in (r.get('data') or []) if isinstance(x, dict))
        page = r.get('next_page')
        if not page:
            break
    return out


# ---------------------------------------------------------------- install (sync)

def needs_sync():
    key = _key()
    if not key:
        return False
    s, b = state(), bundle()
    if not s.get('enabled', True):
        return False
    if s.get('keyTag') != _key_tag(s, key):
        return True
    for n, v in b.items():
        r = s['skills'].get(n) or {}
        if r.get('status') not in ('installed', 'external') or (r.get('ours') and r.get('hash') != v['hash']):
            return True
    return False


def sync_async(force=False, reason=''):
    """Install or update in the background. A second call while one runs makes it run once more afterwards."""
    if not _sync_lock.acquire(blocking=False):
        _sync_again.set()
        return False
    s = state()
    s['running'] = True
    _save(s)

    def go():
        try:
            sync(force=force, reason=reason)
            while _sync_again.is_set():
                _sync_again.clear()
                sync(force=False, reason='again')
        finally:
            s2 = state()
            s2['running'] = False
            _save(s2)
            _sync_lock.release()
    threading.Thread(target=go, daemon=True, name='ai-skills-sync').start()
    return True


def sync(force=False, reason=''):
    """Bring the key's workspace up to date with the bundle. Returns the state. Never deletes a skill."""
    key = _key()
    s = state()
    s['lastSync'] = now_iso()
    s['error'] = ''
    if not key:
        s['status'] = 'nokey'
        _save(s)
        return s
    tag = _key_tag(s, key)
    if s.get('keyTag') and s['keyTag'] != tag:
        for r in s['skills'].values():           # another key: maybe another workspace; the list below decides again
            r['status'] = 'pending'
    s['keyTag'] = tag
    b = bundle()
    try:
        listing = _list_custom(key)
    except SkillAPIError as e:
        s['status'], s['error'] = 'failed', _clean(e, key)
        for n in b:
            r = s['skills'].setdefault(n, {})
            if r.get('status') != 'installed':
                r.update(status='failed', error=s['error'])
        _save(s)
        _log_activity(s, 'Could not install the AI skills: ' + s['error'])
        return s
    by_id = {x.get('id'): x for x in listing}
    by_label = {}
    by_name = {}
    for x in listing:
        dn = str(x.get('display_name') or '')
        if dn.endswith(LABEL):
            by_label.setdefault(dn[:-len(LABEL)], x)
        else:
            by_name.setdefault(dn, x)
    s['status'] = 'installing'
    _save(s)
    created = updated = failed = 0
    for n, v in b.items():
        r = s['skills'].setdefault(n, {})
        mine = by_id.get(r.get('id')) if r.get('ours') else None
        mine = mine or by_label.get(n)
        try:
            if mine:
                if r.get('id') != mine['id']:
                    r.update(id=mine['id'], ours=True, hash='', version=mine.get('latest_version_id') or '',
                             versionAt=mine.get('updated_at') or mine.get('created_at') or '')   # found by its label: refresh it
                if r.get('hash') == v['hash'] and not force:
                    r.update(status='installed', error='')
                    continue
                r.update(status='installing')
                _save(s)
                ver = _api('POST', f'/v1/skills/{urllib.parse.quote(mine["id"])}/versions', key, files=v['files'], timeout=300)
                r.update(status='installed', error='', hash=v['hash'], version=ver.get('id') or '',
                         versionAt=ver.get('created_at') or now_iso(), at=now_iso())
                updated += 1
            else:
                other = by_name.get(n)
                if other and not force and r.get('status') == 'external' and r.get('id') == other['id']:
                    continue                         # someone else's skill of this name, already found earlier: still used as it is
                r.update(status='installing')
                _save(s)
                try:
                    sk = _api('POST', '/v1/skills', key, fields={'display_name': n + LABEL}, files=v['files'], timeout=300)
                except SkillAPIError as e:
                    other = by_name.get(n)
                    if other and 400 <= e.code < 500 and e.code not in (401, 403):
                        # the workspace already has a skill with this name that the CMS did not make: use it, never change it
                        r.clear()
                        r.update(id=other['id'], ours=False, status='external', version=other.get('latest_version_id') or '',
                                 versionAt=other.get('updated_at') or other.get('created_at') or '', error='', at=now_iso())
                        continue
                    raise
                r.clear()
                r.update(id=sk.get('id'), ours=True, status='installed', error='', hash=v['hash'], at=now_iso(),
                         version=sk.get('latest_version_id') or '', versionAt=sk.get('updated_at') or sk.get('created_at') or now_iso())
                created += 1
        except SkillAPIError as e:
            r.update(status='failed', error=_clean(e, key))
            failed += 1
        _save(s)
    for n in list(s['skills']):
        if n not in b:
            s['skills'].pop(n)                   # no longer bundled: forgotten here, left alone in the workspace
    s['status'] = 'failed' if failed else 'done'
    s['error'] = f'{failed} skill{"s" if failed != 1 else ""} could not be installed' if failed else ''
    _save(s)
    if created or updated or failed:
        bits = [f'{created} installed' if created else '', f'{updated} updated' if updated else '', f'{failed} failed' if failed else '']
        _log_activity(s, 'AI skills: ' + ', '.join(x for x in bits if x))
    return s


def _log_activity(s, summary):
    try:
        store.log('ai skills', 'ai:skills', summary)
    except Exception:
        pass


def key_changed():
    """Settings saved or removed the Claude key."""
    if _key():
        sync_async(reason='key')
    else:
        s = state()
        s['status'] = 'nokey'
        _save(s)


def start():
    """At server start: sync in the background when a key exists and the bundle or the key changed."""
    try:
        s = state()
        if s.get('running'):
            s['running'] = False                  # a sync cut short by a restart
            _save(s)
        if needs_sync():
            threading.Timer(3, lambda: sync_async(reason='start')).start()
    except Exception:
        pass


# ---------------------------------------------------------------- which mode a task runs in

def ready(task, names=None):
    """(True, '') when every skill the task needs is installed for the current key; else (False, the reason in plain words).
    names: the skills of an SEO skill run, instead of the task's own."""
    names = list(names) if names else (TASKS.get(task) or TASKS['write'])[0]
    if not names:
        return True, ''
    key = _key()
    if not key:
        return False, 'Add your Claude key in Settings › Advanced to use the Claude skills.'
    s = state()
    if task not in STRICT and not s.get('enabled', True):
        return False, 'Skills are switched off in Settings › Advanced › Claude skills.'
    recs = {n: s['skills'].get(n) or {} for n in names}
    missing = [n for n, r in recs.items() if r.get('status') not in ('installed', 'external') or not r.get('id')]
    if s.get('keyTag') != _key_tag(s, key) or (missing and s.get('running')):
        return False, 'The Claude skills are being installed for this key. Try again in a minute.'
    if missing:
        errs = [recs[n].get('error') for n in missing if recs[n].get('error')]
        return False, (f'The Claude skills are not installed ({", ".join(missing[:4])}{" and more" if len(missing) > 4 else ""})'
                       + (f': {errs[0]}' if errs else '') + '. Open Settings › Advanced › Claude skills and press Reinstall.')
    return True, ''


def plan(task, names=None):
    """Which mode a task runs in. Raises ValueError with the reason when it needs skills that cannot be used (no fallback)."""
    names_, guides = TASKS.get(task) or TASKS['write']
    names = [n for n in (names or []) if n in SKILL_NAMES][:MAX_SKILLS] or names_
    p = {'task': task, 'mode': 'guide' if guides else 'plain', 'skills': [], 'names': [], 'guides': guides, 'reason': ''}
    if not names:
        return p
    s = state()
    if task not in STRICT and not s.get('enabled', True):
        p['reason'] = 'Skills are switched off'        # the owner's choice for generation features, not a fallback
        return p
    ok, why = ready(task, names)
    if not ok:
        raise ValueError(why)
    p.update(mode='skills', names=list(names)[:MAX_SKILLS],
             skills=[{'type': 'custom', 'skill_id': s['skills'][n]['id'], 'version': 'latest'} for n in names][:MAX_SKILLS])
    return p


def installed_versions(names):
    """[{'name', 'version' (the API's version id), 'versionAt' (its date), 'id', 'managed'}] of the skills as installed now, for an audit report."""
    s = state()
    return [{'name': n, 'version': (s['skills'].get(n) or {}).get('version') or '', 'versionAt': (s['skills'].get(n) or {}).get('versionAt') or '',
             'id': (s['skills'].get(n) or {}).get('id', ''), 'managed': bool((s['skills'].get(n) or {}).get('ours'))} for n in names]


SKILL_REJECT = re.compile(r'skill|container|code[_ ]execution|tool|beta', re.I)


def _skill_rejection(e):
    """An API refusal of the skills part of the request (not of the key, the model or the bill)."""
    code = getattr(e, 'code', 0) or 0
    return code in (400, 403, 404, 409, 413, 422) and bool(SKILL_REJECT.search(getattr(e, 'detail', '') or str(e)))


# ---------------------------------------------------------------- the request runner

def _usage_add(total, u):
    for k in ('input_tokens', 'output_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens'):
        total[k] = (total.get(k) or 0) + (u.get(k) or 0)
    stu = u.get('server_tool_use') or {}
    if isinstance(stu, dict):
        total['code_execution_requests'] = (total.get('code_execution_requests') or 0) + (stu.get('code_execution_requests') or 0)
    for k, v in u.items():                        # any reported container or execution time, whatever its name
        if isinstance(v, (int, float)) and ('second' in k or 'execution_time' in k):
            total['container_seconds'] = (total.get('container_seconds') or 0) + v
    for k, v in (stu.items() if isinstance(stu, dict) else []):
        if isinstance(v, (int, float)) and ('second' in k or 'execution_time' in k):
            total['container_seconds'] = (total.get('container_seconds') or 0) + v
    return total


def _final_text(content):
    """The answer: the text after the last tool step (Claude may talk between code runs)."""
    blocks = [b for b in content or [] if isinstance(b, dict)]
    last = -1
    for i, b in enumerate(blocks):
        t = str(b.get('type') or '')
        if t == 'server_tool_use' or t.endswith('tool_result') or t == 'tool_use':
            last = i
    tail = [b.get('text', '') for b in blocks[last + 1:] if b.get('type') == 'text']
    if not ''.join(tail).strip():
        tail = [b.get('text', '') for b in blocks if b.get('type') == 'text']
    return ''.join(tail).strip()


def _containers():
    if not hasattr(_tls, 'containers'):
        _tls.containers = {}
    return _tls.containers


def _exchange(ai, prompt, p, effort, max_tokens, schema, tools=None, system_text=None):
    """One task: requests until Claude ends its turn. tools: {'defs': [client tool definitions], 'run': fn(name, input) ->
    (text, is_error), 'turns': max requests, 'seconds': wall clock, 'cancelled': fn() -> bool} for a task that calls the
    CMS's own tools (an SEO skill run): each tool_use is answered with its result and the task goes on."""
    m = ai.model()
    skills = p['mode'] == 'skills'
    sys_text = (system_text or ai.SYSTEM) + TOKEN_RULES + (SKILL_NOTE.format(names=', '.join(p['names'])) if skills else '')
    system = [{'type': 'text', 'text': sys_text}]
    g = guide(p['guides']) if p['mode'] == 'guide' else ''
    if g:
        system.append({'type': 'text', 'text': 'Guidance for this kind of request:\n\n' + g})
    if p['task'] not in ('ping', 'guidelines'):
        from . import guidelines
        own = guidelines.for_ai()
        if own:
            system.append({'type': 'text', 'text': own})
    system[-1]['cache_control'] = {'type': 'ephemeral'}
    body = {'model': m, 'max_tokens': max_tokens, 'system': system}
    beta = ''
    oc = {}
    if ai.EFFORT_MODELS.match(m):
        oc['effort'] = effort
    if schema and not skills:                     # structured outputs on the plain request; with skills the JSON is extracted
        oc['format'] = {'type': 'json_schema', 'schema': schema}
    if oc:
        body['output_config'] = oc
    if m in ai.FALLBACK_MODELS:
        body['fallbacks'] = 'default'
        beta = 'server-side-fallback-2026-07-01'
    if skills:
        body['tools'] = [dict(CODE_EXEC)]
    if tools and tools.get('defs'):
        defs = [dict(d) for d in tools['defs']]
        defs[-1]['cache_control'] = {'type': 'ephemeral'}      # the tool list is the same every turn: cache it
        body['tools'] = body.get('tools', []) + defs
    max_turns = int((tools or {}).get('turns') or MAX_TURNS)
    max_seconds = int((tools or {}).get('seconds') or TASK_SECONDS)
    cancelled = (tools or {}).get('cancelled') or (lambda: False)
    ckey = ','.join(sorted(x['skill_id'] for x in p['skills']))
    cid = _containers().get(ckey) if skills else None
    msgs = [{'role': 'user', 'content': prompt}]
    usage, turns, t0 = {}, 0, time.time()
    res = None
    for turns in range(1, max_turns + 1):
        if cancelled():
            raise ai.AIError('Stopped.', 499)
        if time.time() - t0 > max_seconds:
            raise ai.AIError('Claude took too long with the skills. Try again, or ask for less.', 504)
        body['messages'] = msgs
        if skills:
            body['container'] = {'skills': p['skills'], **({'id': cid} if cid else {})}
        try:
            res = ai._post(body, beta=beta, timeout=SKILLS_TIMEOUT if skills else 180)
        except ai.AIError as e:
            if skills and cid and getattr(e, 'code', 0) in (400, 404, 409) and re.search(r'container', getattr(e, 'detail', '') or str(e), re.I):
                cid = None                        # an expired container: go on in a new one
                _containers().pop(ckey, None)
                msgs = msgs[:1]
                continue
            raise
        _usage_add(usage, res.get('usage') or {})
        cid = ((res.get('container') or {}).get('id')) or cid
        if skills and cid:
            _containers()[ckey] = cid
        if res.get('stop_reason') == 'pause_turn':
            msgs = msgs + [{'role': 'assistant', 'content': res.get('content') or []}]
            continue
        if res.get('stop_reason') == 'tool_use' and tools and tools.get('run'):
            results = []
            for b in res.get('content') or []:
                if isinstance(b, dict) and b.get('type') == 'tool_use':
                    if cancelled():
                        raise ai.AIError('Stopped.', 499)
                    try:
                        text, is_err = tools['run'](b.get('name') or '', b.get('input') or {})
                    except Exception as e:             # a tool's own failure goes back to Claude as an error, never the stack
                        text, is_err = f'Error: {str(e)[:300] or e.__class__.__name__}', True
                    results.append({'type': 'tool_result', 'tool_use_id': b.get('id'), 'content': str(text or '(empty)'),
                                    **({'is_error': True} if is_err else {})})
            if results:
                msgs = msgs + [{'role': 'assistant', 'content': res.get('content') or []}, {'role': 'user', 'content': results}]
                continue
        break
    else:
        raise ai.AIError('Claude did not finish in time with the skills. Try again or ask for less.', 504)
    return res, {'usage': usage, 'turns': turns, 'container': bool(cid), 'model': res.get('model') or m}


def run(prompt, task=None, effort='low', max_tokens=16000, meta=None, schema=None, names=None, tools=None, system_text=None):
    """One Claude task. Returns the answer's text; raises ai.AIError. meta (a dict) gets usage, model, mode and skills.
    names: the skills to attach (an SEO skill run); tools: the CMS's own tools for it (see _exchange)."""
    from . import ai
    task = task if task in TASKS else 'write'
    t0 = time.time()
    entry = {'time': now_iso(), 'task': task, 'mode': 'skills' if (TASKS[task][0] or names) else 'plain', 'skills': [], 'ok': False}
    try:
        try:
            p = plan(task, names or (route(task, prompt) if task != 'skill' else None))
        except ValueError as e:
            entry['mode'] = 'refused'
            raise ai.AIError(str(e), 409)
        entry.update(mode=p['mode'], skills=p['names'], note=p['reason'])
        try:
            res, info = _exchange(ai, prompt, p, effort, max_tokens, schema, tools=tools, system_text=system_text)
        except ai.AIError as e:
            if p['mode'] == 'skills' and _skill_rejection(e):
                reason = 'Claude did not accept the skills: ' + _clean(getattr(e, 'detail', '') or e)
                _note_rejection(task, reason)
                raise ai.AIError(reason + ' Open Settings › Advanced › Claude skills and press Reinstall.', 502, code=e.code, detail=e.detail)
            raise
        stop = res.get('stop_reason')
        entry.update(model=info['model'], turns=info['turns'])
        _entry_usage(ai, entry, info['usage'], info['model'])
        if meta is not None:
            meta['usage'] = info['usage']
            meta['model'] = info['model']
            meta['mode'] = p['mode']
            meta['skills'] = p['names']
        if stop == 'refusal':
            raise ai.AIError('Claude declined this request. Reword it and try again.', 422)
        text = _final_text(res.get('content'))
        if meta is not None:
            meta['turns'] = info['turns']
        if stop == 'max_tokens':
            raise ai.AIError('The answer was too long and got cut off. Select a smaller part or ask for less.', 422)
        if not text:
            raise ai.AIError('Claude returned an empty answer. Try again.', 502)
        entry['ok'] = True
        return text
    except ai.AIError as e:
        entry['error'] = _clean(e)
        raise
    finally:
        entry['ms'] = int((time.time() - t0) * 1000)
        _log_usage(entry)


def _entry_usage(ai, entry, usage, model):
    entry.update(input=usage.get('input_tokens') or 0, output=usage.get('output_tokens') or 0,
                 cacheRead=usage.get('cache_read_input_tokens') or 0, cacheWrite=usage.get('cache_creation_input_tokens') or 0,
                 codeExec=usage.get('code_execution_requests') or 0)
    if usage.get('container_seconds'):
        entry['containerSeconds'] = round(usage['container_seconds'], 1)
    entry['cost'] = ai.price_of(model, usage)


def _note_rejection(task, reason):
    s = state()
    s['lastRejection'] = {'time': now_iso(), 'task': task, 'reason': reason}
    _save(s)


def _log_usage(entry):
    try:
        with _usage_lock:
            log = store.get(USAGE_KEY) or []
            log.insert(0, entry)
            store.backend.put(USAGE_KEY, log[:USAGE_KEEP])
    except Exception:
        pass


def usage_log(limit=100):
    return (store.get(USAGE_KEY) or [])[:limit]


# ---------------------------------------------------------------- what the admin shows

def public():
    s, b = state(), bundle()
    key = _key()
    tag_ok = bool(key) and s.get('keyTag') == _key_tag(s, key)
    groups = []
    for g in GROUPS:
        parts = []
        for n in g['skills']:
            r = s['skills'].get(n) or {}
            st = r.get('status') or 'pending'
            if not tag_ok and st in ('installed', 'external'):
                st = 'pending'
            parts.append({'name': n, 'status': st, 'version': r.get('version') or '', 'versionAt': r.get('versionAt') or '', 'error': r.get('error', ''), 'ours': bool(r.get('ours')),
                          'changed': bool(r.get('ours') and n in b and r.get('hash') != b[n]['hash']), 'bundled': n in b,
                          'installedAt': r.get('at', '')})
        groups.append({k: g[k] for k in ('id', 'title', 'source', 'licence', 'use')} | {'parts': parts})
    return {'enabled': s.get('enabled', True), 'hasKey': bool(key), 'running': bool(s.get('running')), 'status': s.get('status', ''),
            'error': s.get('error', ''), 'lastSync': s.get('lastSync', ''), 'lastRejection': s.get('lastRejection'),
            'ready': {t: dict(zip(('ok', 'reason'), ready(t))) for t, v in TASKS.items() if v[0]},
            'groups': groups, 'tasks': {t: {'label': TASK_LABELS[t], 'skills': v[0], 'always': t in STRICT} for t, v in TASKS.items() if v[0]},
            'codeExecTool': CODE_EXEC['type']}
