"""Build only the pages named, for previewing a redesign without a full build.

    python3 preview.py capabilities/roadmap solutions/sales-led

Runs build.py's own pipeline for those pages and writes just their index.html files. It does not clear
assets/media, rebuild tokens, fonts or the block CSS, run the security, feedback or careers writers, or touch
tools/build-report.json. Run the full build (python3 build.py) to publish everything together.
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build as B  # noqa: E402


class _NoWipe:
    def __getattr__(self, n):
        return getattr(shutil, n)

    @staticmethod
    def rmtree(*a, **k):
        return None


class _Some(list):
    """The full page list for membership tests, only the chosen pages when iterated."""
    def __init__(self, full, some):
        super().__init__(full)
        self._some = some

    def __iter__(self):
        return iter(self._some)


def main(names):
    full = list(B.PAGES)
    want = []
    for n in names:
        n = n.strip().strip('/')
        hit = [p for p in full if p.strip('/') == n]
        if not hit:
            raise SystemExit('preview.py: no page ' + n)
        want += hit
    report_path = os.path.join(B.WEB2, 'tools', 'build-report.json')
    saved = open(report_path, encoding='utf-8').read() if os.path.exists(report_path) else None
    B.shell.PAGE_PATHS.update(full)
    B.PAGES = _Some(full, want)
    B.shutil = _NoWipe()
    noop = lambda *a, **k: None  # noqa: E731
    B.shell.write_tokens = noop
    B.build_fonts = noop
    B.build_css = lambda *a, **k: {}
    B.write_not_found = noop
    B.copy_visualizations = noop
    B.CAREERS.write = noop
    # Breadcrumbs and social-card tags rewrite pages in place: only the pages being previewed, so
    # parallel previews never write each other's pages.
    only = {p.strip('/') for p in want}
    # /security and /capabilities/feedback get their redesigned bodies from their own writers: run each one only
    # when its page is previewed (a no-op here dropped the redesign from a previewed page).
    if 'security' not in only:
        B.SECURITY.write = noop
    if 'capabilities/feedback' not in only:
        B.FEEDBACK.write = noop
    _crumbs, _stamp = B.CRUMBS.write, B.OG.stamp
    B.CRUMBS.write = lambda root: _crumbs(root, only)
    B.OG.stamp = lambda root: _stamp(root, only)
    # /videos is written only by the full build (it borrows a built capability page's stylesheets), and the
    # video bands go only into the pages being previewed.
    B.VIDEOS.write_page = noop
    _vwrite, _vglob = B.VIDEOS.write, B.VIDEOS.glob.glob

    def _videos(root):
        def mine(pat, recursive=False):
            keep = []
            for p in _vglob(pat, recursive=recursive):
                rel = os.path.relpath(os.path.dirname(p), root).replace(os.sep, '/')
                if (rel if rel != '.' else '') in only:
                    keep.append(p)
            return keep
        B.VIDEOS.glob.glob = mine
        try:
            return _vwrite(root)
        finally:
            B.VIDEOS.glob.glob = _vglob
    B.VIDEOS.write = _videos

    # The other passes that walk every built page (h1 sizes, eyebrows, readable paragraphs, self-playing tabs,
    # hero levelling) see only the pages being previewed, so a preview never rewrites a page another preview wrote.
    import glob as _glob

    def _scoped(fn):
        def run(root, *a, **k):
            real = _glob.glob

            def mine(pat, *ga, **gk):
                keep = []
                for p in real(pat, *ga, **gk):
                    if os.path.basename(p) != 'index.html':
                        keep.append(p)
                        continue
                    rel = os.path.relpath(os.path.dirname(p), root).replace(os.sep, '/')
                    if (rel if rel != '.' else '') in only:
                        keep.append(p)
                return keep
            _glob.glob = mine
            try:
                return fn(root, *a, **k)
            finally:
                _glob.glob = real
        return run
    B.LEDES.size_h1 = _scoped(B.LEDES.size_h1)
    B.LEDES.eyebrows = _scoped(B.LEDES.eyebrows)
    B.READABLE.write = _scoped(B.READABLE.write)
    B.REGISTER.write = _scoped(B.REGISTER.write)
    B.HOME_DEMO.close_bands = _scoped(B.HOME_DEMO.close_bands)
    B.AUTOTABS.write = _scoped(B.AUTOTABS.write)
    B.AUTOTABS.write_herofit = _scoped(B.AUTOTABS.write_herofit)
    try:
        B.main()
    finally:
        if saved is not None:
            open(report_path, 'w', encoding='utf-8').write(saved)
    print('preview built:', ', '.join(p.strip('/') for p in want))


if __name__ == '__main__':
    main(sys.argv[1:])
