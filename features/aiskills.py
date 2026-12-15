"""Settings › Advanced › Claude › Skills: the Agent Skills the AI features use, their install status, and the AI usage log.
The work is in features/_ai_skills.py; this module gives it routes and starts the install check when the server starts."""
from . import _ai_skills as S


def get_skills(h, login):
    out = S.public()
    out['usage'] = S.usage_log(30)
    h.json(out)


def post_install(h, login):
    """Reinstall: check the workspace again and upload a fresh version of every skill the CMS made."""
    if not S._key():
        return h.json({'error': 'Add a Claude key first.'}, 400)
    s = S.state()
    if not s.get('enabled', True):
        return h.json({'error': 'Skills are switched off. Switch them on first.'}, 400)
    S.sync_async(force=bool(h.body_json().get('force', True)), reason='reinstall')
    out = S.public()
    out['running'] = True
    h.json(out)


def post_settings(h, login):
    b = h.body_json()
    s = S.state()
    if 'enabled' in b:
        s['enabled'] = bool(b['enabled'])
        S._save(s)
        S._log_activity(s, 'Switched AI skills ' + ('on' if s['enabled'] else 'off'))
        if s['enabled'] and S.needs_sync():
            S.sync_async(reason='enabled')
    h.json(S.public())


def get_usage(h, login):
    h.json({'items': S.usage_log(int(h.query().get('limit') or 100) if str(h.query().get('limit') or '').isdigit() else 100)})


def on_start(ctx):
    S.start()


ROUTES = {
    ('GET', 'ai/skills'): ('settings.manage', get_skills),
    ('POST', 'ai/skills/install'): ('settings.manage', post_install),
    ('POST', 'ai/skills/settings'): ('settings.manage', post_settings),
    ('GET', 'ai/usage'): ('settings.manage', get_usage),
}
