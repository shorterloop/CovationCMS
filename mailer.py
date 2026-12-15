"""Send email through ZeptoMail or SendGrid, with the keys from .env. Only the standard library."""
import json
import urllib.error
import urllib.request

from envfile import get


def provider():
    p = get('EMAIL_PROVIDER').lower()
    if p == 'zepto' and get('ZEPTO_API_KEY'):
        return 'zepto'
    if p == 'sendgrid' and get('SENDGRID_API_KEY'):
        return 'sendgrid'
    if get('ZEPTO_API_KEY'):
        return 'zepto'
    if get('SENDGRID_API_KEY'):
        return 'sendgrid'
    return ''


def sender():
    return {'email': get('EMAIL_FROM') or get('ZEPTO_EMAIL'), 'name': get('EMAIL_FROM_NAME') or get('ZEPTO_NAME') or 'Website'}


def status():
    """What the admin may see: never the keys."""
    s = sender()
    return {'configured': bool(provider() and s['email']), 'provider': provider(), 'from': s['email'], 'fromName': s['name']}


def send(to, subject, html, text='', reply_to=None):
    """to: an address or a list of addresses. Raises RuntimeError with the provider's message when sending fails."""
    to = [to] if isinstance(to, str) else list(to)
    p, s = provider(), sender()
    if not p or not s['email']:
        raise RuntimeError('Email is not set up. Add a ZeptoMail or SendGrid key and a from address in Settings → Keys and connections.')
    if p == 'zepto':
        key = get('ZEPTO_API_KEY')
        auth = key if key.lower().startswith('zoho-enczapikey') else f'Zoho-enczapikey {key}'
        host = get('ZEPTO_HOST') or 'api.zeptomail.in'
        body = {'from': {'address': s['email'], 'name': s['name']},
                'to': [{'email_address': {'address': a}} for a in to],
                'subject': subject, 'htmlbody': html}
        if text:
            body['textbody'] = text
        if reply_to:
            body['reply_to'] = [{'address': reply_to}]
        req = urllib.request.Request(f'https://{host}/v1.1/email', data=json.dumps(body).encode(), method='POST',
                                     headers={'Authorization': auth, 'Content-Type': 'application/json', 'Accept': 'application/json'})
    else:
        body = {'personalizations': [{'to': [{'email': a} for a in to]}], 'from': {'email': s['email'], 'name': s['name']},
                'subject': subject, 'content': ([{'type': 'text/plain', 'value': text}] if text else []) + [{'type': 'text/html', 'value': html}]}
        if reply_to:
            body['reply_to'] = {'email': reply_to}
        req = urllib.request.Request('https://api.sendgrid.com/v3/mail/send', data=json.dumps(body).encode(), method='POST',
                                     headers={'Authorization': f'Bearer {get("SENDGRID_API_KEY")}', 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return {'ok': True, 'provider': p, 'status': r.status}
    except urllib.error.HTTPError as e:
        detail = e.read().decode('utf-8', 'replace')[:500]
        raise RuntimeError(f'{p} refused the email ({e.code}): {detail}') from None
    except urllib.error.URLError as e:
        raise RuntimeError(f'Could not reach {p}: {e.reason}') from None
