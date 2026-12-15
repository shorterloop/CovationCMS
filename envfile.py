"""Read KEY=VALUE lines from a .env file into os.environ (values already in the environment win)."""
import os
import re

LINE = re.compile(r'^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$')


def parse(text):
    out = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        m = LINE.match(line)
        if not m:
            continue
        key, value = m.group(1), m.group(2)
        if len(value) >= 2 and value[0] == value[-1] and value[0] in '"\'':
            value = value[1:-1]
        elif ' #' in value:
            value = value.split(' #', 1)[0].rstrip()
        out[key] = value
    return out


def load(path):
    """Load path into os.environ. Returns the names it set."""
    try:
        values = parse(path.read_text(encoding='utf-8'))
    except OSError:
        return []
    names = []
    for k, v in values.items():
        if k not in os.environ:
            os.environ[k] = v
            names.append(k)
    return names


LOOKUP = None       # set by the server: keys saved in Settings (the database) win over .env


def get(name, default=''):
    if LOOKUP:
        v = LOOKUP(name)
        if v:
            return v.strip()
    return os.environ.get(name, default).strip()


def quote(value):
    value = str(value)
    if '\n' in value or '\r' in value:
        raise ValueError('A value in .env cannot contain a line break')
    return '"' + value + '"'


def save(path, values):
    """Set KEY="value" lines in the .env file at path (owner-only), keeping every other line as it is.
    A value of None removes the key. The new values take effect in os.environ at once."""
    try:
        lines = path.read_text(encoding='utf-8').splitlines()
    except FileNotFoundError:
        lines = []
    todo = dict(values)
    out = []
    for line in lines:
        m = LINE.match(line) if line.strip() and not line.lstrip().startswith('#') else None
        if m and m.group(1) in todo:
            v = todo.pop(m.group(1))
            if v is not None:
                out.append(f'{m.group(1)}={quote(v)}')
            continue
        out.append(line)
    added = {k: v for k, v in todo.items() if v is not None}
    if added:
        if out and out[-1].strip():
            out.append('')
        out += [f'{k}={quote(v)}' for k, v in added.items()]
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text('\n'.join(out) + '\n', encoding='utf-8')
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    for k, v in values.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = str(v)
