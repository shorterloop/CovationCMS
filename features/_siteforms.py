"""The forms a theme brings with it (contact, careers, newsletter...), sent to Leads like the ones made in Forms.

Nothing is changed in the drafts. Every build reads the <form>s of each page, gives each a form record of its own
('forms/defs/site-...', with 'site': True) and marks the published <form> so /_cms/siteforms.js can send it here:

    mode 'send'   the page sends the form to Leads itself and answers the visitor. The default for a form that only opens
                  the visitor's email app (action="mailto:..."): those messages are lost when no email app opens.
    mode 'copy'   the theme sends the form its own way, as before, and Leads gets a copy.
    mode 'off'    the form is left alone.

Left out always: searches, sign-in forms (a password field), dialogs, forms that only change the address (GET), and forms
with nothing to write in. The same form on several pages is one record. forms.py stores, filters and emails them.
"""
import hashlib
import re
from html.parser import HTMLParser

from features import _formkit as kit
from features._formkit import esc

MODES = ('send', 'copy', 'off')
SKIP_TYPES = {'submit', 'button', 'reset', 'image', 'file', 'range', 'color'}
TEXTS = {'text', 'email', 'tel', 'url', 'textarea'}
TRAP = re.compile(r'(^|[-_])hp$|honeypot|hp-field', re.I)
MAILNOTE = re.compile(r'\b(?:e-?mail|mail) (?:app|program|client)\b|nothing is sent', re.I)
EMAIL = re.compile(r'^[^\s@<>"]+@[^\s@<>"]+\.[a-z]{2,}$', re.I)

# ================================================================ kinds of leads

TYPES = [('contact', 'Contact'), ('demo', 'Demo request'), ('careers', 'Job application'), ('newsletter', 'Newsletter'), ('download', 'Download'),
         ('partner', 'Partner'), ('waitlist', 'Waiting list'), ('security', 'Security report'), ('feedback', 'Feedback'), ('question', 'Question'), ('other', 'Other')]
TYPE_IDS = {k for k, _ in TYPES}
GUESS = [('careers', r'career|\bjobs?\b|applicant|resume|hiring'), ('security', r'security|vulnerab|\bsec[-_ ]'), ('partner', r'partner'),
         ('waitlist', r'wait-?list|notify|early.access|coming.soon'), ('demo', r'\bdemo\b|book.a.(?:demo|call|meeting)'), ('newsletter', r'newsletter|subscribe'),
         ('download', r'download|white.?paper|e-?book|handbook|lead-capture|to my email|get the (?:guide|paper|report)'), ('feedback', r'feedback|survey|rating'),
         ('contact', r'contact|get.in.touch|enquir|inquir|send message'), ('question', r'compar|\bask\b|question')]


def guess_type(words, page='', only_email=False):
    """The kind of lead a form brings, from its name, class and button, then from the address of its page."""
    for text in (words, page):
        for kind, pat in GUESS:
            if re.search(pat, text or '', re.I):
                return kind
        if only_email:
            return 'newsletter'
    return 'other'


# ================================================================ reading the forms of a page

class _Forms(HTMLParser):
    VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.lines = [0]
        for m in re.finditer('\n', text):
            self.lines.append(m.end())
        self.forms, self.form, self.stack, self.labels = [], None, [], {}
        self.label, self.option, self.button, self.legend = None, None, None, None
        self.before = ''                                  # the words just before a control: the label of a fill-in-the-blank sentence

    def at(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_starttag(self, tag, attrs):
        a = {k: (v if v is not None else '') for k, v in attrs}
        if tag == 'form' and not self.form:
            self.form = {'start': self.at(), 'tag': self.get_starttag_text(), 'attrs': a, 'controls': [], 'buttons': [], 'end': None}
        if tag == 'label':
            self.label = {'for': a.get('for', ''), 'text': '', 'controls': []}
        if tag == 'legend':
            self.legend = ''
        if self.form:
            if tag in ('input', 'select', 'textarea'):
                trap = any(TRAP.search(c) for _, at in self.stack for c in at.get('class', '').split()) or any('data-lead-honeypot' in at for _, at in self.stack)
                c = {'tag': tag, 'type': (a.get('type') or 'text').lower() if tag == 'input' else tag, 'attrs': a, 'start': self.at(), 'raw': self.get_starttag_text(),
                     'label': '', 'before': self.before, 'options': [], 'trap': trap, 'set': next((at['_set'] for t, at in reversed(self.stack) if t == 'fieldset'), None)}
                self.form['controls'].append(c)
                if self.label is not None:
                    self.label['controls'].append(c)
            elif tag == 'option' and self.form['controls'] and self.form['controls'][-1]['tag'] == 'select':
                self.option = {'value': a.get('value'), 'text': ''}
            elif tag == 'button' and (a.get('type') or 'submit').lower() == 'submit':
                self.button = {'text': '', 'start': self.at() + len(self.get_starttag_text()), 'end': None}
        if tag not in self.VOID:
            if tag == 'fieldset':
                a['_set'] = {'legend': ''}
            self.stack.append((tag, a))

    def handle_endtag(self, tag):
        if tag == 'label' and self.label is not None:
            text = kit_text(self.label['text'])
            if self.label['for']:
                self.labels.setdefault(self.label['for'], text)
            for c in self.label['controls']:
                c['label'] = c['label'] or text
            self.label = None
        if tag == 'legend' and self.legend is not None:
            for t, a in reversed(self.stack):
                if t == 'fieldset':
                    a['_set']['legend'] = kit_text(self.legend)
                    break
            self.legend = None
        if tag in ('option', 'select') and self.option is not None:
            o = self.option
            self.form['controls'][-1]['options'].append(kit_text(o['value'] if o['value'] is not None else o['text']))
            self.option = None
        if tag == 'button' and self.button is not None:
            self.button['end'] = self.at()
            self.form['buttons'].append(self.button)
            self.button = None
        if tag == 'form' and self.form:
            self.form['end'] = self.at()
            self.forms.append(self.form)
            self.form = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.option is not None:
            self.option['text'] += data
        elif self.label is not None and not data.strip().isdigit():       # "1" in a circle beside the words is not the label
            self.label['text'] += ' ' + data
        elif self.form and self.label is None and re.search(r'[^\W\d_]', data) and not any(t == 'button' for t, _ in self.stack):
            self.before = kit_text(data)
        if self.legend is not None:
            self.legend += data
        if self.button is not None:
            self.button['text'] += data


def kit_text(s):
    s = re.sub(r'\s+', ' ', s or '').strip()
    return re.sub(r'\s*(?:\*|\(?optional\)?)$', '', s, flags=re.I).strip()


def wanted(f):
    a = f['attrs']
    if 'cmsf__form' in a.get('class', '') or 'data-cms-skip' in a or a.get('role', '').lower() == 'search':
        return False
    if a.get('method', '').lower() in ('dialog', 'get') or re.search(r'/search\b', a.get('action', '')):
        return False
    types = [c['type'] for c in f['controls'] if not c['trap']]
    return not any(t in ('password', 'search') for t in types) and any(t in TEXTS for t in types)


def read(text):
    """The theme's own forms on a page, with their fields named: each control gets 'key', None when it is not sent."""
    if '<form' not in text.lower():
        return []
    # code and comments are blanked out (same length), so a <form> written inside a script is never taken for one
    plain = re.sub(r'<(script|style)\b.*?</\1\s*>|<!--.*?-->', lambda m: ' ' * len(m.group(0)), text, flags=re.S | re.I)
    out = []
    for m in re.finditer(r'<form\b[^>]*>.*?</form\s*>', plain, re.S | re.I):      # only the forms are parsed: most pages have none to send
        p = _Forms(m.group(0))
        try:
            p.feed(m.group(0))
            p.close()
        except Exception:
            continue
        if not p.forms or not wanted(p.forms[0]):
            continue
        f, at = p.forms[0], m.start()
        f['start'] += at
        f['end'] += at
        for x in f['controls']:
            x['start'] += at
        for x in f['buttons']:
            x['start'] += at
            x['end'] += at
        for c in f['controls']:
            a = c['attrs']
            said = a.get('aria-label') or a.get('placeholder') or ''
            if re.match(r'(?:e\.g|for example|example)\b', said, re.I):
                said = c['before'] or said
            c['label'] = (p.labels.get(a.get('id', '')) or c['label'] or said or a.get('name') or a.get('id') or '')[:200].strip()
        names = [c['attrs'].get('name', '') for c in f['controls']]
        taken, fields, by_name, traps = set(), [], {}, []
        for c in f['controls']:
            t, name = c['type'], c['attrs'].get('name', '')
            c['key'] = None
            if t in SKIP_TYPES or (t == 'hidden' and re.search(r'csrf|token|nonce|^_', name, re.I)):
                continue
            good = re.fullmatch(r'[A-Za-z][\w-]{0,59}', name)
            if c['trap']:
                c['key'] = '_website'
                if good:
                    traps.append(name)
                continue
            many = t in ('radio', 'checkbox') and name and names.count(name) > 1
            if many and name in by_name:
                fld = by_name[name]
            else:
                key = name if good and name not in taken else kit.new_id(c['label'] or t, taken)
                taken.add(key)
                label = ((c['set'] or {}).get('legend') if many else '') or c['label'] or key
                fld = {'id': key, 'type': t if t in ('email', 'tel', 'url', 'number', 'date', 'textarea', 'select', 'radio', 'checkbox', 'hidden') else 'text',
                       'label': label, 'required': 'required' in c['attrs'] and not many}
                if t == 'select':
                    fld['options'] = [o for o in c['options'] if o][:50]
                if many:
                    fld['options'] = []
                    by_name[name] = fld
                fields.append(fld)
            c['key'] = fld['id']
            if many:
                v = c['attrs'].get('value') or c['label']
                c['value'] = v
                if v and v not in fld['options']:
                    fld['options'].append(v)
        if not any(x['type'] != 'hidden' for x in fields):
            continue
        a = f['attrs']
        cls = (a.get('class') or a.get('id') or '').split()
        shape = [cls[0] if cls else '', [(x['type'], re.sub(r'\d+', '', x['id'])) for x in fields]]
        slug = re.sub(r'[^a-z0-9]+', '-', (cls[0] if cls else 'form').lower()).strip('-')[:30] or 'form'
        f['id'] = f'site-{slug}-{hashlib.sha1(repr(shape).encode()).hexdigest()[:6]}'
        f['fields'], f['traps'] = fields, traps
        mail = re.match(r'mailto:([^?]+)', a.get('action', ''), re.I)
        f['mail'] = mail.group(1).strip() if mail and EMAIL.match(mail.group(1).strip()) else ''
        f['mailto'] = a.get('action', '').lower().startswith('mailto:')
        out.append(f)
    return out


def address(rel):
    p = re.sub(r'(^|/)index\.html?$', r'\1', rel or '')
    return '/' + re.sub(r'\.html?$', '', p).strip('/')


def record(f, rel):
    """The form record a theme's form starts with. People change the name, the kind and the rest in Forms."""
    a, page = f['attrs'], address(rel)
    words = ' '.join([a.get('class', ''), a.get('id', ''), a.get('name', ''), a.get('action', '')] + [v for k, v in a.items() if k.startswith('data-') and len(v) < 60 and '/' not in v]
                     + [b['text'] for b in f['buttons']])
    shown = [x for x in f['fields'] if x['type'] not in ('hidden', 'checkbox')]
    kind = guess_type(words, page, only_email=len(shown) == 1 and shown[0]['type'] == 'email')
    note = 'Thank you. We got your message.'
    if kind == 'careers':
        note = 'Thank you. We got your details.' + (f' Please email your resume to {f["mail"]}.' if f['mail'] else '')
    elif kind == 'security':
        note = 'Thank you. We got your report.'
    return {'id': f['id'], 'site': True, 'name': f'{dict(TYPES)[kind]} ({page})', 'leadType': kind, 'mode': 'send' if f['mailto'] else 'copy', 'mailto': f['mailto'],
            'fields': f['fields'], 'traps': f['traps'], 'submitLabel': 'Send',
            'success': {'mode': 'message', 'message': note, 'url': ''}, 'notify': {'to': [f['mail']] if f['mail'] else [], 'subject': ''}}


# ================================================================ marking the published page

def _attr(tag, name, value):
    """The start tag with one attribute set (or taken off when value is None)."""
    tag = re.sub(rf'\s{name}(?:\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s>]+))?(?=[\s/>])', '', tag, count=1, flags=re.I)
    if value is None:
        return tag
    end = '/>' if tag.endswith('/>') else '>'
    return f'{tag[:-len(end)].rstrip()} {name}="{esc(value)}"{end}'


def mark(text, found, defs, url, test, rel):
    """The page with its forms marked for /_cms/siteforms.js. (text, how many were marked)"""
    edits, n, page = [], 0, address(rel)
    for f in found:
        d = defs.get(f['id'])
        if not d or d.get('mode') == 'off':
            continue
        n += 1
        tag = _attr(_attr(f['tag'], 'data-cms-lead', f['id']), 'data-cms-lead-mode', d['mode'])
        if d['mode'] == 'send':                    # works without JavaScript too: the browser posts it here
            for name, v in (('action', url), ('method', 'post'), ('enctype', None), ('novalidate', None)):
                tag = _attr(tag, name, v)
            tag += f'<input type="hidden" name="_form" value="{esc(f["id"])}"><input type="hidden" name="_t" value=""><input type="hidden" name="_p" value="{esc(page)}">' + \
                   ('<input type="hidden" name="_preview" value="1">' if test else '')
            inner = text[f['start'] + len(f['tag']):f['end']]
            off = f['start'] + len(f['tag'])
            if f['mailto']:                        # "Write the email" and "Your email app sends it" are no longer true
                for b in f['buttons']:
                    if re.search(r'mail', b['text'], re.I):
                        bits = list(re.finditer(r'[^<>]*[^\s<>][^<>]*', re.sub(r'<[^>]*>', lambda m: '<' * len(m.group(0)), text[b['start']:b['end']])))
                        if bits:
                            edits.append((b['start'] + bits[-1].start(), b['start'] + bits[-1].end(), esc(d.get('submitLabel') or 'Send')))
                for m in re.finditer(r'<(p|span|small|div)\b([^>]*)>([^<]*)</\1\s*>', inner, re.I):
                    if MAILNOTE.search(m.group(3)) and not re.search(r'\shidden\b', m.group(2)):
                        e = off + m.start() + len(m.group(1)) + 1
                        edits.append((e, e, ' hidden style="display:none"'))
        edits.append((f['start'], f['start'] + len(f['tag']), tag))
        for c in f['controls']:
            if c.get('key'):
                edits.append((c['start'], c['start'] + len(c['raw']), _attr(c['raw'], 'data-cms-field', c['key'])))
    out, last = [], 0
    for s, e, new in sorted(edits, key=lambda x: (x[0], x[1])):
        if s < last:
            continue
        out += [text[last:s], new]
        last = e
    return ''.join(out) + text[last:], n


# ================================================================ what was sent

def clean(form, values):
    """(values by field, errors). The theme checked its own form: here only sizes, and an email that can be answered."""
    data, errors = {}, {}
    for f in form['fields'][:60]:
        vals = [v.strip() for v in values.get(f['id'], []) if v.strip()]
        v = ', '.join(dict.fromkeys(vals)) if f.get('options') and f['type'] == 'checkbox' else (vals[0] if vals else '')
        if f['type'] == 'checkbox' and not f.get('options'):
            v = 'yes' if v else ''
        data[f['id']] = v[:5000 if f['type'] == 'textarea' else 500]
        if f.get('required') and form.get('mode') == 'send' and not v:
            errors[f['id']] = 'Please fill this in.'
        elif f['type'] == 'email' and v and not EMAIL.match(v):
            errors[f['id']] = 'Write an email address like name@example.com.'
    if not any(data[f['id']] for f in form['fields'] if f['type'] not in ('hidden', 'checkbox', 'select', 'radio')):
        errors.setdefault('_', 'The form is empty.')
    return data, errors


def lead_type(form, data):
    """The kind of this lead: a contact form with a "Reason" of "Request a demo" brings a demo request."""
    kind = form.get('leadType') if form.get('leadType') in TYPE_IDS else guess_type(f'{form.get("id", "")} {form.get("name", "")} {form.get("submitLabel", "")}')
    if kind == 'contact':
        for f in form.get('fields', []):
            if f['type'] in ('select', 'radio') and data.get(f['id']):
                g = guess_type(data[f['id']])
                if g in ('demo', 'partner', 'careers', 'security', 'feedback'):
                    return g
    return kind
