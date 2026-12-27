"""Where a fact can get its value (features/facts.py): a price in Stripe, or a cell of a spreadsheet on the web.

    stripe  {'kind', 'product', 'productName', 'currency', 'interval', 'count', 'show': 'billed'|'month'|'year', 'whole'}
            The amount of a price in Stripe never changes: a new price takes the place of the old one. So a fact follows "the
            active price of this product, in this currency, billed this often". When two fit, nobody can say which one is
            meant (it may be a discount for one customer): the product's default price wins, else that is an error.
    sheet   {'kind', 'url', 'cell'}: a Google Sheet anyone with the link can view, or any address that gives CSV.

read(source) gives the words for the page, or raises SourceError with what to do about it.
CMS_STRIPE_API is another address for Stripe's API (tests only).
"""
import csv
import io
import os
import re
import time
import urllib.parse
from decimal import ROUND_HALF_UP, Decimal

from features import _webmaster_net as net

SECRET = 'STRIPE_READ_KEY'
VERSION = '2024-06-20'
SYMBOLS = {'usd': '$', 'eur': '€', 'gbp': '£', 'inr': '₹', 'jpy': '¥'}
NO_CENTS = set('bif clp djf gnf jpy kmf krw mga pyg rwf vnd vuv xaf xof xpf'.split())
THREE = set('bhd jod kwd omr tnd'.split())
MONTHS = {'month': 1, 'year': 12}
SHEET_ERRORS = re.compile(r'#(REF|N/A|VALUE|NAME|DIV/0|NUM|ERROR|NULL)[!?]?$|loading\.*$', re.I)
CELL = re.compile(r'([A-Z]{1,3})([1-9]\d{0,4})$')
MAX_SHEET = 2 * 1024 * 1024
_cache = {}


class SourceError(ValueError):
    pass


# ================================================================ Stripe

def key_problem(key):
    if key.startswith(('sk_', 'pk_')):
        return 'Use a restricted key (it starts with rk_) that can only read Products and Prices. This kind of key is not accepted.'
    if not re.fullmatch(r'rk_(live|test)_[A-Za-z0-9]{10,240}', key):
        return 'That does not look like a restricted key from Stripe. It starts with rk_live_.'
    return ''


def stripe_prices(key, fresh=False):
    """Every active price that has one amount: [{'id', 'product', 'productName', 'default', 'currency', 'interval', 'count', 'amount', 'nickname'}]"""
    if not key:
        raise SourceError('Stripe is not connected. Connect it on the Facts screen.')
    if not fresh and _cache.get('key') == key and time.time() - _cache['time'] < 60:
        return _cache['prices']
    out, after = [], ''
    base = (os.environ.get('CMS_STRIPE_API') or 'https://api.stripe.com').rstrip('/')
    for _ in range(20):
        q = {'active': 'true', 'limit': '100', 'expand[]': 'data.product', **({'starting_after': after} if after else {})}
        try:
            _, d, _ = net.call_json('GET', f'{base}/v1/prices?{urllib.parse.urlencode(q)}', headers={'Authorization': 'Bearer ' + key, 'Stripe-Version': VERSION}, timeout=20)
        except net.ApiError as e:
            if e.status == 401:
                raise SourceError('Stripe does not accept this key. Connect Stripe on the Facts screen with one that works.')
            if e.status == 403:
                raise SourceError('The Stripe key may not read prices. Give it Read for both Products and Prices.')
            raise SourceError('Stripe could not be read just now' + (f' (it answered {e.status})' if e.status else ''))
        rows = d.get('data') if isinstance(d, dict) else None
        if not isinstance(rows, list):
            raise SourceError('Stripe gave an answer that could not be read')
        for p in rows:
            prod, rec = p.get('product'), p.get('recurring') or {}
            amount = p.get('unit_amount_decimal') or p.get('unit_amount')
            if not isinstance(prod, dict) or not prod.get('active') or amount is None or p.get('transform_quantity') or rec.get('usage_type') == 'metered':
                continue
            default = prod.get('default_price')
            out.append({'id': p['id'], 'product': prod['id'], 'productName': str(prod.get('name') or prod['id'])[:120], 'currency': p['currency'],
                        'interval': rec.get('interval') or '', 'count': int(rec.get('interval_count') or 1) if rec else 0, 'amount': str(amount),
                        'nickname': str(p.get('nickname') or '')[:80], 'default': (default.get('id') if isinstance(default, dict) else default) == p['id']})
        if not d.get('has_more') or not rows:
            break
        after = rows[-1]['id']
    else:
        raise SourceError('This Stripe account has too many active prices to go through')
    _cache.update(key=key, time=time.time(), prices=out)
    return out


FOLLOWS = ('product', 'currency', 'interval', 'count')


def one_price(source, prices):
    fit = [p for p in prices if all(p[k] == source[k] for k in FOLLOWS)]
    if not fit:
        raise SourceError(f'Stripe has no active price for {source["productName"]} {often(source)} any more')
    if len(fit) > 1:
        fit = [p for p in fit if p['default']] or fit
    if len(fit) > 1:
        raise SourceError(f'Stripe has {len(fit)} active prices for {source["productName"]} {often(source)}: '
                          f'{", ".join(sorted({words(p, p) for p in fit}))}. Archive the ones you no longer sell, or make one the default price.')
    return fit[0]


def often(s):
    if not s['interval']:
        return 'paid once'
    return f'billed every {s["count"]} {s["interval"]}s' if s['count'] > 1 else f'billed every {s["interval"]}'


def words(price, source):
    """The amount as it is written on a page: $5,000, or $417 a month's worth of it."""
    cur, show = price['currency'], source.get('show') or 'billed'
    digits = 0 if cur in NO_CENTS else 3 if cur in THREE else 2
    v = Decimal(price['amount']) / 10 ** digits
    if show != 'billed':
        if price['interval'] not in MONTHS:
            raise SourceError('Only a price billed by the month or the year can be shown per month or per year')
        v = v / (MONTHS[price['interval']] * price['count']) * MONTHS[show]
    v = v.quantize(Decimal(1) if source.get('whole') else Decimal(1).scaleb(-digits), ROUND_HALF_UP)
    text = f'{v:,.0f}' if v == v.to_integral_value() else f'{v:,f}'
    return SYMBOLS[cur] + text if cur in SYMBOLS else f'{cur.upper()} {text}'


# ================================================================ spreadsheets

def sheet_csv(url):
    """The address that gives the sheet as CSV. A link copied from Google Sheets becomes its export address."""
    u = urllib.parse.urlsplit(str(url or '').strip())
    if u.scheme not in ('https', 'http') or not u.hostname:
        raise SourceError('Paste the link of the spreadsheet. It starts with https://')
    if u.hostname != 'docs.google.com':
        return u.geturl()
    q = {**dict(urllib.parse.parse_qsl(u.query)), **dict(urllib.parse.parse_qsl(u.fragment))}
    gid = q.get('gid', '')
    if gid and not gid.isdigit():
        raise SourceError('That link to a Google Sheet could not be read')
    m = re.match(r'/spreadsheets/(?:u/\d+/)?d/(e/)?([\w-]+)', u.path)
    if not m:
        raise SourceError('That is not a link to a Google Sheet')
    if m[1]:
        return f'https://docs.google.com/spreadsheets/d/e/{m[2]}/pub?output=csv' + (f'&gid={gid}&single=true' if gid else '')
    return f'https://docs.google.com/spreadsheets/d/{m[2]}/export?format=csv' + (f'&gid={gid}' if gid else '')


def sheet_cell(source):
    at = CELL.match(source['cell'])
    try:
        r = net.safe_fetch(sheet_csv(source['url']), max_bytes=MAX_SHEET, timeout=15, max_redirects=5)
    except net.FetchError as e:
        raise SourceError(f'The spreadsheet could not be read: {e}')
    if r['status'] in (401, 403) or 'html' in r['contentType'].lower() or urllib.parse.urlsplit(r['url']).hostname == 'accounts.google.com':
        raise SourceError('The spreadsheet is not open to read. In Google Sheets, share it as "Anyone with the link: Viewer".')
    if r['status'] != 200:
        raise SourceError(f'The spreadsheet could not be read (its address answered {r["status"]})')
    if r['truncated']:
        raise SourceError('The spreadsheet is too big. Keep the values for the website in a small one.')
    col = 0
    for ch in at[1]:
        col = col * 26 + ord(ch) - 64
    try:
        rows = list(csv.reader(io.StringIO(r['body'].decode('utf-8-sig', 'replace'), newline='')))
    except csv.Error:
        raise SourceError('The spreadsheet could not be read as CSV')
    try:
        v = re.sub(r'\s+', ' ', rows[int(at[2]) - 1][col - 1]).strip()
    except IndexError:
        v = ''
    if not v:
        raise SourceError(f'Cell {source["cell"]} is empty')
    if SHEET_ERRORS.match(v):
        raise SourceError(f'Cell {source["cell"]} shows an error: {v}')
    return v


# ================================================================ both

def clean(s, key):
    """A source as it is kept, from what the admin sent."""
    if not isinstance(s, dict):
        raise SourceError('Choose where the value comes from')
    if s.get('kind') == 'stripe':
        p = next((p for p in stripe_prices(key, fresh=True) if p['id'] == s.get('price') or all(p[k] == s.get(k) for k in FOLLOWS)), None)
        if not p:
            raise SourceError('Choose a price from Stripe')
        out = {'kind': 'stripe', 'productName': p['productName'], **{k: p[k] for k in FOLLOWS},
               'show': s.get('show') if s.get('show') in ('month', 'year') else 'billed', 'whole': s.get('whole') is True}
    elif s.get('kind') == 'sheet':
        cell = str(s.get('cell') or '').strip().upper().replace('$', '')
        if not CELL.match(cell):
            raise SourceError('Write the cell as a letter and a number, such as B2')
        out = {'kind': 'sheet', 'url': str(s.get('url') or '').strip()[:1000], 'cell': cell}
        sheet_csv(out['url'])
    else:
        raise SourceError('Choose where the value comes from')
    return {**out, 'auto': s.get('auto') is True}


def read(source, key, fresh=False):
    if source['kind'] == 'stripe':
        return words(one_price(source, stripe_prices(key, fresh)), source)
    return sheet_cell(source)
