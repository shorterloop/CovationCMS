"""Social media profiles from Settings: the template's social icon links point at them, and search engines learn them.

A link counts as a social icon when it has no words of its own (or only the network's name) and something about it
names the network: its address (facebook.com), its class or icon (fa-facebook), its label or title. Links with
words, like a YouTube video in a blog post, are left alone."""
import html
import re

NETWORKS = [  # id, label, address hint, domains, words that name it in classes, labels and icons
    ('facebook', 'Facebook', 'https://www.facebook.com/yourpage', ('facebook.com', 'fb.com', 'fb.me'), ('facebook',)),
    ('x', 'X (Twitter)', 'https://x.com/yourname', ('x.com', 'twitter.com'), ('twitter', 'x-twitter', 'fa-x ', 'icon-x', 'x-logo')),
    ('linkedin', 'LinkedIn', 'https://www.linkedin.com/company/yourcompany', ('linkedin.com', 'lnkd.in'), ('linkedin',)),
    ('instagram', 'Instagram', 'https://www.instagram.com/yourname', ('instagram.com', 'instagr.am'), ('instagram',)),
    ('youtube', 'YouTube', 'https://www.youtube.com/@yourchannel', ('youtube.com', 'youtu.be'), ('youtube',)),
    ('tiktok', 'TikTok', 'https://www.tiktok.com/@yourname', ('tiktok.com',), ('tiktok',)),
    ('github', 'GitHub', 'https://github.com/yourorg', ('github.com',), ('github',)),
    ('threads', 'Threads', 'https://www.threads.net/@yourname', ('threads.net', 'threads.com'), ('threads',)),
    ('bluesky', 'Bluesky', 'https://bsky.app/profile/yourname', ('bsky.app',), ('bluesky', 'bsky')),
    ('mastodon', 'Mastodon', 'https://mastodon.social/@yourname', ('mastodon.social',), ('mastodon',)),
    ('pinterest', 'Pinterest', 'https://www.pinterest.com/yourname', ('pinterest.com', 'pin.it'), ('pinterest',)),
    ('reddit', 'Reddit', 'https://www.reddit.com/r/yourcommunity', ('reddit.com',), ('reddit',)),
    ('discord', 'Discord', 'https://discord.gg/yourinvite', ('discord.gg', 'discord.com'), ('discord',)),
    ('whatsapp', 'WhatsApp', 'https://wa.me/15551234567', ('wa.me', 'whatsapp.com'), ('whatsapp',)),
    ('telegram', 'Telegram', 'https://t.me/yourname', ('t.me', 'telegram.me'), ('telegram',)),
    ('dribbble', 'Dribbble', 'https://dribbble.com/yourname', ('dribbble.com',), ('dribbble',)),
    ('behance', 'Behance', 'https://www.behance.net/yourname', ('behance.net',), ('behance',)),
    ('medium', 'Medium', 'https://medium.com/@yourname', ('medium.com',), ('medium',)),
]
IDS = [n[0] for n in NETWORKS]
LINK = re.compile(r'<a\b([^>]*)>(.*?)</a>', re.S | re.I)
HREF = re.compile(r'''(\shref\s*=\s*)(["'])(.*?)\2''', re.S | re.I)
TAG = re.compile(r'<[^>]+>')


def clean(values):
    """{id: url} with only real https addresses for known networks."""
    out = {}
    for nid in IDS:
        v = str((values or {}).get(nid) or '').strip()
        if not v:
            continue
        if not re.match(r'https://[^\s"<>]+$', v):
            raise ValueError(f'The {dict((n[0], n[1]) for n in NETWORKS)[nid]} address must start with https://')
        out[nid] = v[:300]
    return out


def network_of(attrs, inner):
    """Which network an icon link is for, or None."""
    words = TAG.sub(' ', inner).strip()
    href = (HREF.search(attrs).group(3) if HREF.search(attrs) else '').strip().lower()
    blob = ' ' + (attrs + ' ' + inner).lower().replace('"', ' ').replace("'", ' ') + ' '
    for nid, label, _hint, domains, names in NETWORKS:
        host = re.match(r'https?://(?:www\.|m\.)?([^/:?#]+)', href)
        by_domain = bool(host) and any(host.group(1) == d or host.group(1).endswith('.' + d) for d in domains)
        by_name = any(n in blob for n in names) or (nid == 'x' and re.search(r'aria-label\s*=\s*["\']x["\']', attrs, re.I))
        if not (by_domain or by_name):
            continue
        text = html.unescape(words).strip().lower()
        own = {label.lower(), nid, label.split(' ')[0].lower(), *(n.strip() for n in names)} | {d.split('.')[0] for d in domains}
        if text and text not in own and len(text) > 2:
            return None                      # a link with its own words: not an icon
        return nid
    return None


def apply(text, profiles, hide_missing=False):
    """Point the page's social icon links at the profiles; with hide_missing, drop icons for networks not set."""
    if not profiles and not hide_missing:
        return text

    def one(m):
        attrs, inner = m.group(1), m.group(2)
        if '<a' in inner.lower():
            return m.group(0)
        nid = network_of(attrs, inner)
        if not nid:
            return m.group(0)
        url = profiles.get(nid)
        if not url:
            return '' if hide_missing else m.group(0)
        safe = html.escape(url, quote=True)
        if HREF.search(attrs):
            attrs = HREF.sub(lambda h: f'{h.group(1)}{h.group(2)}{safe}{h.group(2)}', attrs, count=1)
        else:
            attrs += f' href="{safe}"'
        if not re.search(r'\srel\s*=', attrs, re.I):
            attrs += ' rel="me noopener"'
        return f'<a{attrs}>{inner}</a>'
    return LINK.sub(one, text)


def found(text):
    """The networks whose icon links appear in a page, in NETWORKS order."""
    seen = set()
    for m in LINK.finditer(text):
        if '<a' not in m.group(2).lower():
            nid = network_of(m.group(1), m.group(2))
            if nid:
                seen.add(nid)
    return [n for n in IDS if n in seen]


def in_site(site_dir, limit=60):
    """The networks the site's own pages link to with icons (the theme's header and footer, mostly)."""
    seen = set()
    for i, p in enumerate(sorted(site_dir.rglob('*.html'))):
        if i >= limit:
            break
        try:
            seen.update(found(p.read_text(errors='replace')))
        except OSError:
            pass
    return [n for n in IDS if n in seen]
