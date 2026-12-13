"""Analytics: what a visit's request says, in plain words (not a feature: the loader skips _ files).

Sources and channels from the referrer and utm_* tags, browser / system / device from the user agent (only these words
are kept, never the user agent), bots, clean page addresses and screen size classes. Pure functions, no state.
"""
import re
import urllib.parse

CHANNELS = {'direct': 'Direct', 'search': 'Search', 'social': 'Social', 'ai': 'AI assistants', 'email': 'Email',
            'referral': 'Other sites', 'paid': 'Paid ads', 'campaign': 'Campaigns'}

# host (without www.) -> (name, channel). Matched on the host itself or any subdomain of it. AI assistants first:
# gemini.google.com must not count as Google search, and chatgpt.com adds utm_source=chatgpt.com to its links.
KNOWN = {
    'chatgpt.com': ('ChatGPT', 'ai'), 'chat.openai.com': ('ChatGPT', 'ai'), 'openai.com': ('ChatGPT', 'ai'),
    'perplexity.ai': ('Perplexity', 'ai'), 'gemini.google.com': ('Gemini', 'ai'), 'bard.google.com': ('Gemini', 'ai'),
    'copilot.microsoft.com': ('Copilot', 'ai'), 'copilot.cloud.microsoft': ('Copilot', 'ai'), 'claude.ai': ('Claude', 'ai'),
    'you.com': ('You.com', 'ai'), 'phind.com': ('Phind', 'ai'), 'poe.com': ('Poe', 'ai'), 'deepseek.com': ('DeepSeek', 'ai'),
    'meta.ai': ('Meta AI', 'ai'), 'chat.mistral.ai': ('Mistral', 'ai'), 'grok.com': ('Grok', 'ai'), 'kimi.com': ('Kimi', 'ai'),
    'mail.google.com': ('Gmail', 'email'), 'outlook.live.com': ('Outlook', 'email'), 'outlook.office.com': ('Outlook', 'email'),
    'outlook.office365.com': ('Outlook', 'email'), 'mail.yahoo.com': ('Yahoo Mail', 'email'), 'mail.proton.me': ('Proton Mail', 'email'),
    'mail.zoho.com': ('Zoho Mail', 'email'), 'mail.aol.com': ('AOL Mail', 'email'),
    'bing.com': ('Bing', 'search'), 'duckduckgo.com': ('DuckDuckGo', 'search'), 'search.yahoo.com': ('Yahoo', 'search'),
    'yahoo.com': ('Yahoo', 'search'), 'baidu.com': ('Baidu', 'search'), 'ecosia.org': ('Ecosia', 'search'),
    'search.brave.com': ('Brave Search', 'search'), 'qwant.com': ('Qwant', 'search'), 'startpage.com': ('Startpage', 'search'),
    'naver.com': ('Naver', 'search'), 'seznam.cz': ('Seznam', 'search'), 'sogou.com': ('Sogou', 'search'), 'ask.com': ('Ask', 'search'),
    'kagi.com': ('Kagi', 'search'), 'search.aol.com': ('AOL', 'search'),
    'facebook.com': ('Facebook', 'social'), 'fb.com': ('Facebook', 'social'), 'instagram.com': ('Instagram', 'social'),
    't.co': ('X (Twitter)', 'social'), 'twitter.com': ('X (Twitter)', 'social'), 'x.com': ('X (Twitter)', 'social'),
    'linkedin.com': ('LinkedIn', 'social'), 'lnkd.in': ('LinkedIn', 'social'), 'reddit.com': ('Reddit', 'social'),
    'youtube.com': ('YouTube', 'social'), 'youtu.be': ('YouTube', 'social'), 'tiktok.com': ('TikTok', 'social'),
    'threads.net': ('Threads', 'social'), 'threads.com': ('Threads', 'social'), 'bsky.app': ('Bluesky', 'social'),
    'news.ycombinator.com': ('Hacker News', 'social'), 'quora.com': ('Quora', 'social'), 'mastodon.social': ('Mastodon', 'social'),
    'discord.com': ('Discord', 'social'), 't.me': ('Telegram', 'social'), 'web.telegram.org': ('Telegram', 'social'),
    'wa.me': ('WhatsApp', 'social'), 'web.whatsapp.com': ('WhatsApp', 'social'), 'pinterest.com': ('Pinterest', 'social'),
    'snapchat.com': ('Snapchat', 'social'), 'tumblr.com': ('Tumblr', 'social'), 'vk.com': ('VK', 'social'),
}
# Short utm_source values people type, and Google's and Yandex's many country domains.
NAMES = {'chatgpt': 'chatgpt.com', 'openai': 'chatgpt.com', 'perplexity': 'perplexity.ai', 'gemini': 'gemini.google.com',
         'copilot': 'copilot.microsoft.com', 'claude': 'claude.ai', 'google': 'google.com', 'bing': 'bing.com',
         'duckduckgo': 'duckduckgo.com', 'facebook': 'facebook.com', 'fb': 'facebook.com', 'instagram': 'instagram.com', 'ig': 'instagram.com',
         'twitter': 'x.com', 'x': 'x.com', 'linkedin': 'linkedin.com', 'reddit': 'reddit.com', 'youtube': 'youtube.com',
         'tiktok': 'tiktok.com', 'threads': 'threads.net', 'bluesky': 'bsky.app', 'hackernews': 'news.ycombinator.com',
         'hn': 'news.ycombinator.com', 'pinterest': 'pinterest.com', 'gmail': 'mail.google.com', 'outlook': 'outlook.live.com'}
EMAIL_MEDIUMS = {'email', 'e-mail', 'newsletter', 'mail'}
PAID_MEDIUMS = {'cpc', 'ppc', 'paid', 'paidsearch', 'paid-search', 'paid_search', 'cpm', 'cpv', 'display', 'banner', 'ads', 'paidsocial', 'paid-social', 'paid_social'}
SOCIAL_MEDIUMS = {'social', 'social-media', 'social_media', 'sm', 'organic-social', 'organic_social'}


def host_of(url):
    try:
        h = (urllib.parse.urlsplit(url).hostname or '').lower().strip('.')
    except ValueError:
        return ''
    return h[4:] if h.startswith('www.') else h


def known(host):
    """(name, channel) for a host, or None."""
    h = host[2:] if host.startswith('m.') else host
    parts = h.split('.')
    for i in range(len(parts) - 1):
        k = '.'.join(parts[i:])
        if k in KNOWN:
            return KNOWN[k]
    if re.fullmatch(r'(.+\.)?google(\.[a-z]{2,3}){1,2}', h) and not h.startswith(('mail.', 'gemini.', 'bard.')):
        return ('Google', 'search')
    if re.fullmatch(r'(.+\.)?(yandex|ya)(\.[a-z]{2,3}){1,2}', h):
        return ('Yandex', 'search')
    if re.fullmatch(r'(.+\.)?pinterest(\.[a-z]{2,3}){1,2}', h):
        return ('Pinterest', 'social')
    if re.match(r'(webmail|mail)\.', h):
        return ('Webmail', 'email')
    return None


def source(referrer, utm, own_hosts):
    """{'channel', 'source', 'ref'} for the first page of a visit. own_hosts: the site's own hosts (internal links)."""
    us, um = (utm.get('utm_source') or utm.get('ref') or '').strip().lower()[:64], (utm.get('utm_medium') or '').strip().lower()[:64]
    rh = host_of(referrer) if referrer else ''
    if rh in own_hosts:
        rh = ''
    if us:
        k = known(host_of('https://' + NAMES.get(us, us).split('/')[0]))
        name, chan = k if k else ((utm.get('utm_source') or utm.get('ref')).strip()[:48], 'campaign')
        if um in EMAIL_MEDIUMS:
            chan = 'email'
        elif um in PAID_MEDIUMS:
            chan = 'paid'
        elif um in SOCIAL_MEDIUMS and chan != 'ai':
            chan = 'social'
        return {'channel': chan, 'source': name, 'ref': rh}
    if not rh:
        return {'channel': 'direct', 'source': '', 'ref': ''}
    k = known(rh)
    if k:
        return {'channel': k[1], 'source': k[0], 'ref': rh}
    if rh.startswith('android-app:'):
        return {'channel': 'referral', 'source': rh, 'ref': rh}
    return {'channel': 'referral', 'source': rh[:48], 'ref': rh}


# ---------------------------------------------------------------- browsers, systems, devices

BROWSERS = [('Edge', r'Edg(e|A|iOS)?/'), ('Opera', r'OPR/|Opera|OPT/'), ('Samsung Internet', r'SamsungBrowser/'),
            ('Yandex Browser', r'YaBrowser/'), ('Facebook app', r'FBAN|FBAV|FB_IAB'), ('Instagram app', r'Instagram'),
            ('Firefox', r'Firefox/|FxiOS/'), ('Chrome', r'Chrome/|CriOS/|Chromium/'), ('Safari', r'Safari/|AppleWebKit/')]
SYSTEMS = [('iOS', r'iPhone|iPad|iPod'), ('Android', r'Android'), ('ChromeOS', r'CrOS'), ('Windows', r'Windows'),
           ('macOS', r'Mac OS X|Macintosh'), ('Linux', r'Linux|X11')]
BOT = re.compile(r'bot\b|bot/|bot;|crawl|spider|slurp|archiver|facebookexternalhit|embedly|preview|headless|phantom|selenium|'
                 r'puppeteer|playwright|webdriver|lighthouse|pagespeed|gtmetrix|pingdom|uptime|monitor|statuscake|curl/|wget|'
                 r'python|httpclient|http-client|java/|go-http|axios|node-fetch|undici|okhttp|scrapy|libwww|perl|ruby|php/|'
                 r'ahrefs|semrush|mj12|dotbot|petal|bytespider|yandex(bot|images)|baiduspider|duckduck(bot|go-favicons)|'
                 r'google-inspectiontool|googleother|feedfetcher|validator|checker|scan|cfnetwork|electron|cypress', re.I)


def is_bot(ua):
    ua = ua or ''
    return len(ua) < 20 or len(ua) > 600 or not ua.startswith('Mozilla/') or bool(BOT.search(ua))


def browser(ua):
    for name, rx in BROWSERS:
        if re.search(rx, ua):
            return name
    return 'Other'


def system(ua):
    for name, rx in SYSTEMS:
        if re.search(rx, ua):
            return name
    return 'Other'


def device(ua, width):
    if re.search(r'iPad|Tablet|PlayBook|Silk|Kindle', ua) or (re.search(r'Android', ua) and not re.search(r'Mobile', ua)):
        return 'tablet'
    if re.search(r'Mobi|iPhone|iPod|Android.*Mobile|Windows Phone', ua):
        return 'mobile'
    if width and width < 600:
        return 'mobile'
    return 'desktop'


SCREENS = [(576, 'xs'), (992, 's'), (1440, 'm'), (10 ** 6, 'l')]
SCREEN_LABELS = {'xs': 'Phone (under 576 px)', 's': 'Tablet (576–991 px)', 'm': 'Laptop (992–1439 px)', 'l': 'Desktop (1440 px and up)'}
DEVICE_LABELS = {'mobile': 'Phone', 'tablet': 'Tablet', 'desktop': 'Desktop'}


def screen(width):
    for top, k in SCREENS:
        if width < top:
            return k
    return 'l'


def lang(value):
    m = re.match(r'^([a-zA-Z]{2,3})(?:[-_]([a-zA-Z]{2}|\d{3}))?', str(value or ''))
    if not m:
        return ''
    return m.group(1).lower() + ('-' + m.group(2).upper() if m.group(2) else '')


# ---------------------------------------------------------------- addresses

def clean_path(p):
    """A page as people know it: /about, never /about.html or /about/index.html; no query, no fragment."""
    p = str(p or '').split('?')[0].split('#')[0]
    try:
        p = urllib.parse.unquote(p)
    except Exception:
        pass
    if not p.startswith('/'):
        p = '/' + p
    p = re.sub(r'/{2,}', '/', p)
    p = re.sub(r'(^|/)index\.html?$', r'\1', p, flags=re.I)
    p = re.sub(r'\.html?$', '', p, flags=re.I)
    if len(p) > 1:
        p = p.rstrip('/') or '/'
    return ''.join(ch for ch in p if ch >= ' ')[:190]


def clean_link(url):
    """An outbound link or download: host and path only (queries can carry personal details), without .html."""
    try:
        u = urllib.parse.urlsplit(str(url or ''))
    except ValueError:
        return ''
    if u.scheme not in ('http', 'https') or not u.hostname:
        return ''
    host = u.hostname.lower()
    path = re.sub(r'\.html?$', '', u.path or '', flags=re.I).rstrip('/')
    return (host[4:] if host.startswith('www.') else host) + path[:150]


def clean_name(x):
    x = re.sub(r'\s+', ' ', str(x or '')).strip()
    return ''.join(ch for ch in x if ch >= ' ')[:80]
