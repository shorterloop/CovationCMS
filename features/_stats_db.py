"""Analytics storage and queries (not a feature: the loader skips _ files).

MySQL (every real install) keeps three tables of its own, next to the CMS's tables and with the same prefix:

    <prefix>stats_events   one row per page view or event, kept for a number of days (Settings: Keep details for)
                           PRIMARY KEY (day, id): a date range reads one stretch of the table
    <prefix>stats_daily    one row per day, environment, dimension and value: visitors, rows, visits, bounces, seconds
    <prefix>stats_vitals   Web Vitals per day, environment, page and metric as a histogram (4 % wide buckets)

Visitors are counted per day (the visitor hash changes every day), so daily rows add up exactly over any range.
The files backend (automated tests) keeps the same rows as records under stats/ and answers the same questions in Python.
Every query answers in the same shape: {'v', 'visitors', 'n', 'visits', 'bounces', 'dur'}.
"""
import math
import threading

COLS = ('id', 'day', 'hour', 'ts', 'env', 'kind', 'vh', 'entry', 'ex', 'nf', 'path', 'name', 'dur', 'scroll',
        'lcp', 'inp', 'cls', 'fcp', 'ttfb', 'channel', 'source', 'ref', 'utm_source', 'utm_medium', 'utm_campaign',
        'country', 'device', 'browser', 'os', 'screen', 'lang')
KIND = {'page': 1, 'event': 2, 'outbound': 3, 'download': 4, 'form': 5}
VISIT_DIMS = ('channel', 'source', 'ref', 'utm_source', 'utm_medium', 'utm_campaign', 'country', 'device', 'browser', 'os', 'screen', 'lang')
# dimension -> (kind of row, column, flag that must be 1)
DIMS = {'': (1, None, None), 'page': (1, 'path', None), 'entry': (1, 'path', 'entry'), 'exit': (1, 'path', 'ex'),
        'notfound': (1, 'path', 'nf'), 'hour': (1, 'hour', None),
        'event': (2, 'name', None), 'outbound': (3, 'name', None), 'download': (4, 'name', None), 'form': (5, 'name', None)}
DIMS.update({d: (1, d, None) for d in VISIT_DIMS})
ROLL_DIMS = tuple(DIMS)
FILTER_COL = {'page': 'path', 'entry': 'path', 'exit': 'path', 'notfound': 'path', **{d: d for d in VISIT_DIMS}}
EVENT_FILTERS = {'event': 2, 'outbound': 3, 'download': 4, 'form': 5}
VITALS = ('lcp', 'inp', 'cls', 'fcp', 'ttfb')
STEP = math.log(1.04)
UPDATE_MAX = ('dur', 'scroll') + VITALS


def bucket(x):
    return int(math.floor(math.log(1 + max(0, x)) / STEP))


def bucket_value(b):
    """The middle of a bucket, on the same scale as the stored value."""
    return math.exp((b + 0.5) * STEP) - 1


def p75(hist):
    """hist: {bucket: n} -> (75th percentile, n)."""
    total = sum(hist.values())
    if not total:
        return None, 0
    need, run = 0.75 * total, 0
    for b in sorted(hist):
        run += hist[b]
        if run >= need:
            return bucket_value(b), total
    return bucket_value(max(hist)), total


def _metrics(r):
    return {'visitors': int(r.get('visitors') or 0), 'n': int(r.get('n') or 0), 'visits': int(r.get('visits') or 0),
            'bounces': int(r.get('bounces') or 0), 'dur': int(r.get('dur') or 0)}


def merge(parts, limit=None):
    """Rows of several parts (rolled-up days, recent days) added up by value, biggest first."""
    out = {}
    for rows in parts:
        for r in rows:
            k = r['v']
            m = out.setdefault(k, {'v': k, 'visitors': 0, 'n': 0, 'visits': 0, 'bounces': 0, 'dur': 0})
            for f in ('visitors', 'n', 'visits', 'bounces', 'dur'):
                m[f] += int(r.get(f) or 0)
    rows = sorted(out.values(), key=lambda r: (-r['visitors'], -r['n'], str(r['v'])))
    return rows[:limit] if limit else rows


# ================================================================ Python aggregation (files backend, and tests)

def _match(r, d1, d2, env, kind, flag, filters, event_vh):
    if not (d1 <= r['day'] <= d2) or (env and r['env'] != env) or (kind and r['kind'] != kind) or (flag and not r.get(flag)):
        return False
    for dim, val in filters:
        if dim in EVENT_FILTERS:
            if r['vh'] not in event_vh[dim]:
                return False
        elif str(r.get(FILTER_COL[dim]) or '') != str(val):
            return False
    return True


def py_group(rows, key):
    groups = {}
    for r in rows:
        k = key(r)
        g = groups.get(k)
        if g is None:
            g = groups[k] = [set(), 0, 0, 0, 0]
        g[0].add(r['vh'])
        g[1] += 1
        g[2] += r.get('entry') or 0
        g[3] += 1 if r.get('entry') and r.get('ex') else 0
        g[4] += r.get('dur') or 0
    return groups


class FilesEngine:
    """Rows as records (stats/raw/<day>, stats/daily/<day>, stats/vitals/<day>): only for tests without MySQL."""
    name = 'files'

    def __init__(self, backend):
        self.b = backend
        self.cache = {}
        self.lock = threading.RLock()

    def _raw(self, day):
        with self.lock:
            if day not in self.cache:
                self.cache[day] = self.b.get(f'stats/raw/{day}') or []
            return self.cache[day]

    def _days(self, prefix):
        out = []
        for k in self.b.keys(f'stats/{prefix}/'):
            try:
                out.append(int(k.rsplit('/', 1)[1]))
            except ValueError:
                pass
        return sorted(out)

    def _rows(self, d1, d2):
        for day in self._days('raw'):
            if d1 <= day <= d2:
                yield from self._raw(day)

    def insert(self, rows):
        with self.lock:
            touched = set()
            for r in rows:
                self._raw(r['day']).append(dict(r))
                touched.add(r['day'])
            for day in touched:
                self.b.put(f'stats/raw/{day}', self.cache[day])

    def update(self, updates):
        """[(id, day, {'set': {...}, 'max': {...}})]"""
        with self.lock:
            touched = set()
            for rid, day, ch in updates:
                for r in self._raw(day):
                    if r['id'] == rid:
                        r.update(ch.get('set') or {})
                        for k, v in (ch.get('max') or {}).items():
                            r[k] = max(r.get(k) or 0, v)
                        touched.add(day)
                        break
            for day in touched:
                self.b.put(f'stats/raw/{day}', self.cache[day])

    def _event_vh(self, d1, d2, filters):
        out = {}
        for dim, val in filters:
            if dim in EVENT_FILTERS:
                out[dim] = {r['vh'] for r in self._rows(d1, d2) if r['kind'] == EVENT_FILTERS[dim] and r.get('name') == val}
        return out

    def raw_breakdown(self, d1, d2, env, filters, dim, limit):
        kind, col, flag = DIMS[dim]
        ev = self._event_vh(d1, d2, filters)
        rows = [r for r in self._rows(d1, d2) if _match(r, d1, d2, env, kind, flag, filters, ev)]
        g = py_group(rows, (lambda r: r.get(col) if r.get(col) is not None else '') if col else (lambda r: ''))
        out = [{'v': k, 'visitors': len(x[0]), 'n': x[1], 'visits': x[2], 'bounces': x[3], 'dur': x[4]} for k, x in g.items()]
        return merge([out], limit)

    def raw_series(self, d1, d2, env, filters, by):
        if by == 'hour':
            return self.raw_breakdown(d1, d2, env, filters, 'hour', None)
        return self._by_day(d1, d2, env, filters)

    def _by_day(self, d1, d2, env, filters):
        ev = self._event_vh(d1, d2, filters)
        rows = [r for r in self._rows(d1, d2) if _match(r, d1, d2, env, 1, None, filters, ev)]
        g = py_group(rows, lambda r: r['day'])
        return [{'v': k, 'visitors': len(x[0]), 'n': x[1], 'visits': x[2], 'bounces': x[3], 'dur': x[4]} for k, x in g.items()]

    def raw_vitals(self, d1, d2, env, filters):
        ev = self._event_vh(d1, d2, filters)
        out = {}
        for r in self._rows(d1, d2):
            if not _match(r, d1, d2, env, 1, None, filters, ev):
                continue
            for m in VITALS:
                if r.get(m) is not None:
                    k = (m, r['path'], bucket(r[m]))
                    out[k] = out.get(k, 0) + 1
        return [(m, p, b, n) for (m, p, b), n in out.items()]

    def recent(self, since_ts, day1):
        return sorted((r for r in self._rows(day1, 10 ** 7) if r['kind'] == 1 and r['ts'] >= since_ts), key=lambda r: (r['ts'], r['id']))

    # ---- daily rows
    def rollup(self, day):
        rows = list(self._raw(day))
        out, vit = [], {}
        for dim in ROLL_DIMS:
            kind, col, flag = DIMS[dim]
            sel = [r for r in rows if r['kind'] == kind and (not flag or r.get(flag))]
            g = py_group(sel, lambda r: (r['env'], (r.get(col) if r.get(col) is not None else '') if col else ''))
            out += [[env, dim, str(v), len(x[0]), x[1], x[2], x[3], x[4]] for (env, v), x in g.items()]
        for r in rows:
            if r['kind'] == 1:
                for m in VITALS:
                    if r.get(m) is not None:
                        k = (r['env'], m, r['path'], bucket(r[m]))
                        vit[k] = vit.get(k, 0) + 1
        self.b.put(f'stats/daily/{day}', out)
        self.b.put(f'stats/vitals/{day}', [list(k) + [n] for k, n in vit.items()])

    def roll_breakdown(self, d1, d2, env, dim, limit, val=None):
        out = []
        for day in self._days('daily'):
            if d1 <= day <= d2:
                for e, dm, v, vis, n, visits, b, dur in self.b.get(f'stats/daily/{day}') or []:
                    if dm == dim and (not env or e == env) and (val is None or v == str(val)):
                        out.append({'v': v, 'visitors': vis, 'n': n, 'visits': visits, 'bounces': b, 'dur': dur})
        return merge([out], limit)

    def roll_series(self, d1, d2, env):
        out = []
        for day in self._days('daily'):
            if d1 <= day <= d2:
                rows = [{'v': day, 'visitors': x[3], 'n': x[4], 'visits': x[5], 'bounces': x[6], 'dur': x[7]}
                        for x in self.b.get(f'stats/daily/{day}') or [] if x[1] == '' and (not env or x[0] == env)]
                out += merge([rows])
        return out

    def roll_vitals(self, d1, d2, env):
        out = {}
        for day in self._days('vitals'):
            if d1 <= day <= d2:
                for e, m, p, b, n in self.b.get(f'stats/vitals/{day}') or []:
                    if not env or e == env:
                        out[(m, p, b)] = out.get((m, p, b), 0) + n
        return [(m, p, b, n) for (m, p, b), n in out.items()]

    def bounds(self):
        raw, daily = self._days('raw'), self._days('daily')
        return {'rawFirst': raw[0] if raw else None, 'rollFirst': daily[0] if daily else None, 'rawDays': raw}

    def raw_days(self, d1, d2):
        return [d for d in self._days('raw') if d1 <= d <= d2]

    def purge(self, raw_before, roll_before):
        with self.lock:
            for day in self._days('raw'):
                if day < raw_before:
                    self.b.delete(f'stats/raw/{day}')
                    self.cache.pop(day, None)
            for kind in ('daily', 'vitals'):
                for day in self._days(kind):
                    if day < roll_before:
                        self.b.delete(f'stats/{kind}/{day}')

    def wipe(self):
        with self.lock:
            for kind in ('raw', 'daily', 'vitals'):
                for day in self._days(kind):
                    self.b.delete(f'stats/{kind}/{day}')
            self.cache.clear()

    def count_raw(self):
        return sum(len(self._raw(d)) for d in self._days('raw'))


class MySQLEngine:
    name = 'mysql'

    def __init__(self, backend):
        self.b = backend
        p = backend.p
        self.E, self.D, self.V = f'{p}stats_events', f'{p}stats_daily', f'{p}stats_vitals'
        for sql in self.schema():
            backend.x(sql)

    def schema(self):
        return [
            f"""CREATE TABLE IF NOT EXISTS {self.E} (
                day INT UNSIGNED NOT NULL, id BIGINT UNSIGNED NOT NULL, ts INT UNSIGNED NOT NULL, hour TINYINT UNSIGNED NOT NULL,
                env VARCHAR(24) NOT NULL, kind TINYINT UNSIGNED NOT NULL, vh BIGINT UNSIGNED NOT NULL,
                entry TINYINT UNSIGNED NOT NULL DEFAULT 0, ex TINYINT UNSIGNED NOT NULL DEFAULT 0, nf TINYINT UNSIGNED NOT NULL DEFAULT 0,
                path VARCHAR(191) NOT NULL DEFAULT '', name VARCHAR(191) NOT NULL DEFAULT '',
                dur SMALLINT UNSIGNED NOT NULL DEFAULT 0, scroll TINYINT UNSIGNED NOT NULL DEFAULT 0,
                lcp INT UNSIGNED NULL, inp INT UNSIGNED NULL, cls INT UNSIGNED NULL, fcp INT UNSIGNED NULL, ttfb INT UNSIGNED NULL,
                channel VARCHAR(12) NOT NULL DEFAULT '', source VARCHAR(48) NOT NULL DEFAULT '', ref VARCHAR(100) NOT NULL DEFAULT '',
                utm_source VARCHAR(64) NOT NULL DEFAULT '', utm_medium VARCHAR(64) NOT NULL DEFAULT '', utm_campaign VARCHAR(64) NOT NULL DEFAULT '',
                country CHAR(2) NOT NULL DEFAULT '', device VARCHAR(8) NOT NULL DEFAULT '', browser VARCHAR(24) NOT NULL DEFAULT '',
                os VARCHAR(16) NOT NULL DEFAULT '', screen VARCHAR(4) NOT NULL DEFAULT '', lang VARCHAR(12) NOT NULL DEFAULT '',
                PRIMARY KEY (day, id), KEY path_day (path, day), KEY source_day (source, day), KEY country_day (country, day),
                KEY name_day (name, day)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
            f"""CREATE TABLE IF NOT EXISTS {self.D} (
                env VARCHAR(24) NOT NULL, dim VARCHAR(16) NOT NULL, day INT UNSIGNED NOT NULL, val VARCHAR(191) NOT NULL,
                visitors INT UNSIGNED NOT NULL, n INT UNSIGNED NOT NULL, visits INT UNSIGNED NOT NULL,
                bounces INT UNSIGNED NOT NULL, dur BIGINT UNSIGNED NOT NULL,
                PRIMARY KEY (env, dim, day, val), KEY dim_day (dim, day)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
            f"""CREATE TABLE IF NOT EXISTS {self.V} (
                env VARCHAR(24) NOT NULL, metric VARCHAR(4) NOT NULL, day INT UNSIGNED NOT NULL, path VARCHAR(191) NOT NULL,
                bucket SMALLINT UNSIGNED NOT NULL, n INT UNSIGNED NOT NULL,
                PRIMARY KEY (env, metric, day, path, bucket), KEY day_metric (day, metric)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
        ]

    def q(self, sql, params=None):
        return self.b.q(sql, params)

    def x(self, sql, params=None):
        return self.b.x(sql, params)

    def insert(self, rows):
        for i in range(0, len(rows), 400):
            part = rows[i:i + 400]
            one = '(' + ', '.join(['%s'] * len(COLS)) + ')'
            params = []
            for r in part:
                params += [r.get(c) for c in COLS]
            self.x(f'INSERT IGNORE INTO {self.E} ({", ".join(COLS)}) VALUES ' + ', '.join([one] * len(part)), params)

    def update(self, updates):
        for rid, day, ch in updates:
            sets, params = [], []
            for k, v in (ch.get('set') or {}).items():
                sets.append(f'{k} = %s')
                params.append(v)
            for k, v in (ch.get('max') or {}).items():
                sets.append(f'{k} = GREATEST(COALESCE({k}, 0), %s)')
                params.append(v)
            if sets:
                self.x(f'UPDATE {self.E} SET {", ".join(sets)} WHERE day = %s AND id = %s', params + [day, rid])

    def _where(self, d1, d2, env, kind, flag, filters):
        w, p = ['day BETWEEN %s AND %s'], [d1, d2]
        if env:
            w.append('env = %s')
            p.append(env)
        if kind:
            w.append('kind = %s')
            p.append(kind)
        if flag:
            w.append(f'{flag} = 1')
        for dim, val in filters:
            if dim in EVENT_FILTERS:
                w.append(f'vh IN (SELECT vh FROM {self.E} WHERE day BETWEEN %s AND %s AND kind = %s AND name = %s)')
                p += [d1, d2, EVENT_FILTERS[dim], val]
            else:
                w.append(f'{FILTER_COL[dim]} = %s')
                p.append(val)
        return ' AND '.join(w), p

    AGG = 'COUNT(DISTINCT vh) AS visitors, COUNT(*) AS n, SUM(entry) AS visits, SUM(entry * ex) AS bounces, SUM(dur) AS dur'

    def raw_breakdown(self, d1, d2, env, filters, dim, limit):
        kind, col, flag = DIMS[dim]
        w, p = self._where(d1, d2, env, kind, flag, filters)
        sel = col or "''"
        sql = f'SELECT {sel} AS v, {self.AGG} FROM {self.E} WHERE {w} GROUP BY v ORDER BY visitors DESC, n DESC'
        if limit:
            sql += f' LIMIT {int(limit)}'
        return [{'v': r['v'] if r['v'] is not None else '', **_metrics(r)} for r in self.q(sql, p)]

    def raw_series(self, d1, d2, env, filters, by):
        if by == 'hour':
            return self.raw_breakdown(d1, d2, env, filters, 'hour', None)
        w, p = self._where(d1, d2, env, 1, None, filters)
        return [{'v': int(r['v']), **_metrics(r)} for r in self.q(f'SELECT day AS v, {self.AGG} FROM {self.E} WHERE {w} GROUP BY day', p)]

    def raw_vitals(self, d1, d2, env, filters):
        w, p = self._where(d1, d2, env, 1, None, filters)
        out = []
        for m in VITALS:
            rows = self.q(f'SELECT path, FLOOR(LN(1 + {m}) / {STEP!r}) AS b, COUNT(*) AS n FROM {self.E} '
                          f'WHERE {w} AND {m} IS NOT NULL GROUP BY path, b', p)
            out += [(m, r['path'], int(r['b']), int(r['n'])) for r in rows]
        return out

    def recent(self, since_ts, day1):
        return self.q(f'SELECT id, day, ts, env, vh, path, entry, {", ".join(VISIT_DIMS)} FROM {self.E} '
                      f'WHERE day >= %s AND ts >= %s AND kind = 1 ORDER BY ts, id', [day1, since_ts])

    def rollup(self, day):
        self.x(f'DELETE FROM {self.D} WHERE day = %s', [day])
        self.x(f'DELETE FROM {self.V} WHERE day = %s', [day])
        for dim in ROLL_DIMS:
            kind, col, flag = DIMS[dim]
            sel = f'COALESCE({col}, \'\')' if col else "''"
            self.x(f'INSERT INTO {self.D} (env, dim, day, val, visitors, n, visits, bounces, dur) '
                   f'SELECT env, %s, %s, {sel} AS v, {self.AGG} FROM {self.E} WHERE day = %s AND kind = %s'
                   f'{f" AND {flag} = 1" if flag else ""} GROUP BY env, v', [dim, day, day, kind])
        for m in VITALS:
            self.x(f'INSERT INTO {self.V} (env, metric, day, path, bucket, n) '
                   f'SELECT env, %s, %s, path, FLOOR(LN(1 + {m}) / {STEP!r}) AS b, COUNT(*) FROM {self.E} '
                   f'WHERE day = %s AND kind = 1 AND {m} IS NOT NULL GROUP BY env, path, b', [m, day, day])

    def roll_breakdown(self, d1, d2, env, dim, limit, val=None):
        w, p = 'dim = %s AND day BETWEEN %s AND %s', [dim, d1, d2]
        if val is not None:
            w, p = w + ' AND val = %s', p + [str(val)]
        if env:
            w, p = 'env = %s AND ' + w, [env] + p
        sql = (f'SELECT val AS v, SUM(visitors) AS visitors, SUM(n) AS n, SUM(visits) AS visits, SUM(bounces) AS bounces, '
               f'SUM(dur) AS dur FROM {self.D} WHERE {w} GROUP BY val ORDER BY visitors DESC, n DESC')
        if limit:
            sql += f' LIMIT {int(limit)}'
        return [{'v': r['v'], **_metrics(r)} for r in self.q(sql, p)]

    def roll_series(self, d1, d2, env):
        w, p = "dim = '' AND day BETWEEN %s AND %s", [d1, d2]
        if env:
            w, p = 'env = %s AND ' + w, [env] + p
        return [{'v': int(r['v']), **_metrics(r)} for r in self.q(
            f'SELECT day AS v, SUM(visitors) AS visitors, SUM(n) AS n, SUM(visits) AS visits, SUM(bounces) AS bounces, '
            f'SUM(dur) AS dur FROM {self.D} WHERE {w} GROUP BY day', p)]

    def roll_vitals(self, d1, d2, env):
        w, p = 'day BETWEEN %s AND %s', [d1, d2]
        if env:
            w, p = w + ' AND env = %s', p + [env]
        return [(r['metric'], r['path'], int(r['bucket']), int(r['n'])) for r in self.q(
            f'SELECT metric, path, bucket, SUM(n) AS n FROM {self.V} WHERE {w} GROUP BY metric, path, bucket', p)]

    def bounds(self):
        a = self.q(f'SELECT MIN(day) AS d FROM {self.E}')[0]['d']
        b = self.q(f'SELECT MIN(day) AS d FROM {self.D}')[0]['d']
        return {'rawFirst': int(a) if a is not None else None, 'rollFirst': int(b) if b is not None else None}

    def raw_days(self, d1, d2):
        return [int(r['day']) for r in self.q(f'SELECT DISTINCT day FROM {self.E} WHERE day BETWEEN %s AND %s', [d1, d2])]

    def purge(self, raw_before, roll_before):
        while self.x(f'DELETE FROM {self.E} WHERE day < %s LIMIT 50000', [raw_before]) >= 50000:
            pass
        self.x(f'DELETE FROM {self.D} WHERE day < %s', [roll_before])
        self.x(f'DELETE FROM {self.V} WHERE day < %s', [roll_before])

    def wipe(self):
        for t in (self.E, self.D, self.V):
            self.x(f'TRUNCATE TABLE {t}')

    def count_raw(self):
        return int(self.q(f'SELECT COUNT(*) AS n FROM {self.E}')[0]['n'])


def engine_for(backend):
    return MySQLEngine(backend) if getattr(backend, 'name', '') == 'mysql' else FilesEngine(backend)
