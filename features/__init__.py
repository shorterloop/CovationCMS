"""Feature modules. Every .py file in this folder (except this one) is loaded when the server starts.

A module may define any of these. All are optional.

    ROUTES = {('GET', 'blog/posts'): ('blog.write', fn)}
        Admin API under /api/<route>. fn(handler, login) answers with handler.json(...) or handler.fail(...).
        The permission is checked before fn runs (see PERMS in server.py). A route here replaces a built-in route
        with the same method and name, so a feature can take over, for example, ('POST', 'media/upload').
        Every POST must carry the X-CMS: 1 header (server.py checks it), which the admin's api() helper sends.

    PUBLIC = {('POST', '/_forms/submit'): fn}
        Paths on the public site answered without sign-in, fn(handler). Keep them small and strict: they face the internet.

    def transform_html(text, rel, env, ctx): return text
        Every HTML page of every build (env is an environment id) and of /preview/ (env == 'preview').
        Inject analytics, the cookie banner, structured data, minify, ... Must return the page text.

    def build(folder, env, ctx): ...
        After a build is copied into folder (a temp folder) and pages are transformed: add or change files.

    def finish_build(folder, env, ctx): ...
        After every feature's build step: the pages are final (Markdown copies for agents are made here).

    def on_rename_user(old, new, ctx): ...
        Someone changed the email they sign in with (Your account). Move whatever the feature keeps under the old one.

    def on_purge(ctx): ...
        Settings > Purge deleted every template and the site's content (records too, except people, settings,
        keys, 'team/', 'seo/settings'). Forget anything the feature keeps in memory.

    def generated(src, env, ctx): return {'llms.txt': '...'}
        Extra files every build writes. They show in Publishing as "Written by Publish".

    def pages(ctx): return {'blog/index.html': '<!doctype html>...', 'blog/feed.xml': '...'}
        Pages and files this feature makes from its own data, by path. They are published like files of site/
        (a file in site/ with the same path wins), shown at /preview/, listed as changes and in the sitemap
        when they are HTML. Every page still goes through transform_html.

    def before_publish(env, files, ctx, final): ...
        Before anything goes to env. Raise ValueError, with what to do about it, to stop the publish; any other error stops it
        too. files() gives the pages and stylesheets that would be added or changed: {path: {'text', 'made', 'old'}}. Called
        twice: first with time to spare, then (final) once nothing can change any more, when it has to be quick. Going back to
        the version before is not asked about.

    def on_rename_page(old, new, ctx): ...
        A page of the drafts moved to another address (file names; old is empty for a new page). Move whatever the feature
        keeps under the old one.

    def draft_page(text, ctx): return text
        A page of the drafts as it is saved: by a person, an app, going back to an earlier version... Whatever this changes is
        kept in the draft, so it counts as a change and is published like one.

    def on_undo(entry, user, ctx): ...
        A change was undone in Activity (entry is its log entry). Bring what the feature made from it back in step.

    def after_publish(env, entry, ctx): ...
        After a publish or promote to env has been built, deployed and uploaded (IndexNow, cache purges, webhooks).
        entry is the publishing log entry. Runs inside the delivery job when there is one: keep it quick.

    def after_live(env, entry, ctx): ...
        The published version is live where visitors get it: after the host's deploy when one runs (features/deploy.py),
        else right after after_publish. For telling search engines (IndexNow, Bing, Google). Runs in a background job.

    def on_start(ctx): ...

ctx.publish_edits(user, note, env, edit) changes only some words of what env already has, with edit(text) for each page.
ctx.publish(user, note, env, only=[paths]) publishes just those paths (a scheduled post and its lists) to env.
        Once at server start: start threads for scheduled work.

    def on_stop(ctx): ...
        The server is told to stop: end what the feature started. The server waits for it.

    def answer_host(handler): return False
        Before anything else, for every request: True when the feature answered it, by the address it was sent to.

    def about_me(login, ctx): return {...}
        More for the admin to know when it opens (GET me). 'modules' lists scripts that add screens to it.

    SETTINGS_DEFAULTS = {'analytics': {}}
        Defaults for keys in cms-data/settings.json that this feature owns.

    PERMS = {'blog.write': 'Write blog posts'}           extra permission names, with what they allow
    ROLE_PERMS = {'editor': {'blog.write'}}              add permissions to roles

Paid features are in ee/<name>/feature.py and work the same. Without the ee folder the CMS runs as ever.

ctx is the server module: ctx.SITE, ctx.DATA, ctx.settings(), ctx.read(), ctx.write_text(), ctx.save_json(), ctx.jobs, ...
"""
import importlib
import importlib.util
import pathlib
import sys
import traceback

HERE = pathlib.Path(__file__).resolve().parent
PAID = HERE.parent / 'ee'
modules = []
ROUTES, PUBLIC = {}, {}
errors = []


def load(ctx):
    modules.clear(), ROUTES.clear(), PUBLIC.clear(), errors.clear()
    found = [(f.stem, f'features.{f.stem}', None) for f in sorted(HERE.glob('*.py')) if not f.name.startswith('_')]
    found += [(f.parent.name, f'ee_{f.parent.name}', f) for f in sorted(PAID.glob('*/feature.py'))]
    for stem, name, path in found:
        try:
            m = _paid(name, path) if path else importlib.import_module(name)
        except Exception:
            errors.append(f'{stem} did not load. The details are in the server log.')
            sys.stderr.write(f'Feature {stem} did not load:\n{traceback.format_exc()}\n')
            continue
        modules.append(m)
        ROUTES.update(getattr(m, 'ROUTES', {}))
        PUBLIC.update(getattr(m, 'PUBLIC', {}))
    for m in modules:
        if hasattr(m, 'on_start'):
            try:
                m.on_start(ctx)
            except Exception:
                sys.stderr.write(f'Feature {m.__name__} failed to start:\n{traceback.format_exc()}\n')


def _paid(name, path):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, path)
        sys.modules[name] = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(sys.modules[name])
        except BaseException:
            sys.modules.pop(name)
            raise
    return sys.modules[name]


def _each(attr):
    return [getattr(m, attr) for m in modules if hasattr(m, attr)]


def settings_defaults():
    out = {}
    for d in _each('SETTINGS_DEFAULTS'):
        out.update(d)
    return out


def perms():
    out = {}
    for d in _each('PERMS'):
        out.update(d)
    return out


def role_perms():
    out = {}
    for d in _each('ROLE_PERMS'):
        for role, names in d.items():
            out.setdefault(role, set()).update(names)
    return out


def transform_html(text, rel, env, ctx):
    for fn in _each('transform_html'):
        try:
            text = fn(text, rel, env, ctx)
        except Exception:
            sys.stderr.write(f'transform_html failed on {rel}:\n{traceback.format_exc()}\n')
    return text


def pages(ctx):
    out = {}
    for fn in _each('pages'):
        try:
            out.update(fn(ctx) or {})
        except Exception:
            errors.append('A feature could not list its pages. The details are in the server log.')
            sys.stderr.write(f'pages() failed:\n{traceback.format_exc()}\n')
    return out


def before_publish(env, files, ctx, final=False):
    """Unlike the other hooks, an error here is not passed over: a publish that could not be checked does not go out."""
    if not any(m.__name__ == 'features.guidelines' for m in modules) and (ctx.store.get('guidelines/settings', {}) or {}).get('mode') == 'block':
        raise ValueError('Nothing was published: the check of the site guidelines did not load. The details are in the server log.')
    for fn in _each('before_publish'):
        fn(env, files, ctx, final)


def renamed_page(old, new, ctx):
    for fn in _each('on_rename_page'):
        try:
            fn(old, new, ctx)
        except Exception:
            sys.stderr.write(f'on_rename_page failed:\n{traceback.format_exc()}\n')


def draft_page(text, ctx):
    for fn in _each('draft_page'):
        try:
            text = fn(text, ctx)
        except Exception:
            sys.stderr.write(f'draft_page failed:\n{traceback.format_exc()}\n')
    return text


def undone(entry, user, ctx):
    for fn in _each('on_undo'):
        try:
            fn(entry, user, ctx)
        except Exception:
            sys.stderr.write(f'on_undo failed:\n{traceback.format_exc()}\n')


def after_publish(env, entry, ctx):
    for fn in _each('after_publish'):
        try:
            fn(env, entry, ctx)
        except Exception:
            sys.stderr.write(f'after_publish failed:\n{traceback.format_exc()}\n')


def after_live(env, entry, ctx):
    """The published version is live where visitors get it (after the host's deploy, when there is one)."""
    entry['announced'] = True
    for fn in _each('after_live'):
        try:
            fn(env, entry, ctx)
        except Exception:
            sys.stderr.write(f'after_live failed:\n{traceback.format_exc()}\n')


def renamed_user(old, new, ctx):
    for fn in _each('on_rename_user'):
        try:
            fn(old, new, ctx)
        except Exception:
            sys.stderr.write(f'on_rename_user failed:\n{traceback.format_exc()}\n')


def purged(ctx):
    for fn in _each('on_purge'):
        try:
            fn(ctx)
        except Exception:
            sys.stderr.write(f'on_purge failed:\n{traceback.format_exc()}\n')


BUILD_STAGES = {'media_storage': 'Uploading media to the bucket', 'perf': 'Minifying pages, styles and scripts', 'blog': 'Building the blog',
                'urls': 'Writing the redirects'}


def build(folder, env, ctx):
    step = getattr(ctx, 'pub_step', None)
    for m in modules:
        fn = getattr(m, 'build', None)
        if not fn:
            continue
        if step:
            step(BUILD_STAGES.get(m.__name__.rsplit('.', 1)[-1], 'Finishing the pages'))
        fn(folder, env, ctx)
    for m in modules:                            # after every build step: work on the final pages (Markdown copies)
        fn = getattr(m, 'finish_build', None)
        if fn:
            if step:
                step('Writing the Markdown copies for AI agents')
            try:
                fn(folder, env, ctx)
            except Exception:
                sys.stderr.write(f'finish_build failed:\n{traceback.format_exc()}\n')


def unlisted(ctx):
    """Pages a feature keeps out of search results, and so out of sitemap.xml."""
    out = set()
    for fn in _each('unlisted'):
        try:
            out |= set(fn(ctx))
        except Exception:
            sys.stderr.write(f'unlisted() failed:\n{traceback.format_exc()}\n')
    return out


def generated(src, env, ctx):
    out = {}
    for fn in _each('generated'):
        try:
            out.update(fn(src, env, ctx) or {})
        except Exception:
            sys.stderr.write(f'generated() failed:\n{traceback.format_exc()}\n')
    return out
