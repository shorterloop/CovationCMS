// The grammar checker's thread: Harper (harper.js, WebAssembly) runs here so typing never waits for it.
// Messages in: { id, op, args }. Out: { id, result } or { id, error }. Results are plain data, with offsets in
// JavaScript string units (Harper counts characters, so text with emoji is converted).
import { LocalLinter, Dialect } from '../vendor/harper-3.2.0/index.js';
import { slimBinary } from '../vendor/harper-3.2.0/slimBinary.js';

const DIALECTS = { 'en-US': Dialect.American, 'en-GB': Dialect.British, 'en-CA': Dialect.Canadian, 'en-AU': Dialect.Australian, 'en-IN': Dialect.Indian };
// Checks that only make noise on web copy: headings, buttons and menu labels are not sentences.
const QUIET = ['SentenceCapitalization', 'LongSentences', 'Spaces', 'UnclosedQuotes', 'CorrectNumberSuffix', 'EllipsisLength', 'BoringWords', 'ExpandTimeShorthands', 'ExpandMinimum',
  'OxfordComma', 'RoadMap'];   // a style choice, and a word every product site uses

let linter = null, defaults = null;

async function config(rulesOff) {
  defaults ||= await linter.getDefaultLintConfig();
  const c = { ...defaults };
  for (const r of [...QUIET, ...(rulesOff || [])]) if (r in c) c[r] = false;
  await linter.setLintConfig(c);
}

function utf16Map(text) {
  if (!/[\uD800-\uDFFF]/.test(text)) return null;
  const map = [];
  let u = 0;
  for (const ch of text) { map.push(u); u += ch.length; }
  map.push(u);
  return map;
}

function plain(lint, rule, map) {
  const span = lint.span();
  const at = i => (map ? map[Math.min(i, map.length - 1)] : i);
  const out = {
    rule, kind: lint.lint_kind(), kindLabel: lint.lint_kind_pretty(), message: lint.message(),
    start: at(span.start), end: at(span.end),
    suggestions: lint.suggestions().map(s => { const r = { kind: s.kind(), text: s.get_replacement_text() }; s.free(); return r; }),
  };
  span.free(); lint.free();
  return out;
}

// Several checks can flag the same words ("adress": a spelling mistake, or "a dress"?). Show one problem with every
// fix, the spelling ones first; where problems overlap, keep one, as Harper's own de-duplication would.
const rank = x => (/^(Spelling|Typo)$/.test(x.kind) ? 0 : 1);
function merge(all) {
  const bySpan = new Map();
  for (const x of all.sort((a, b) => rank(a) - rank(b))) {
    const k = `${x.start}:${x.end}`;
    const first = bySpan.get(k);
    if (!first) { bySpan.set(k, x); continue; }
    for (const s of x.suggestions) if (!first.suggestions.some(f => f.kind === s.kind && f.text === s.text)) first.suggestions.push(s);
  }
  const kept = [];
  for (const x of [...bySpan.values()].sort((a, b) => a.start - b.start || rank(a) - rank(b))) {
    const last = kept[kept.length - 1];
    if (last && x.start < last.end) { if (rank(x) < rank(last)) kept[kept.length - 1] = x; continue; }
    kept.push(x);
  }
  return kept;
}

const ops = {
  async init({ lang, words, rulesOff }) {
    linter = new LocalLinter({ binary: slimBinary, dialect: DIALECTS[lang] ?? Dialect.American });
    await linter.setup();
    if (words && words.length) await linter.importWords(words);
    await config(rulesOff);
    return true;
  },
  async lint({ texts }) {
    const out = [];
    for (const text of texts) {
      if (!text || !/[a-z]{2}/i.test(text)) { out.push([]); continue; }
      const map = utf16Map(text);
      const groups = await linter.organizedLints(text, { language: 'plaintext', dedup: false });
      const all = [];
      for (const [rule, lints] of Object.entries(groups)) for (const l of lints) all.push(plain(l, rule, map));
      out.push(merge(all));
    }
    return out;
  },
  async dialect({ lang }) { await linter.setDialect(DIALECTS[lang] ?? Dialect.American); return true; },
  async words({ words }) { await linter.clearWords(); if (words.length) await linter.importWords(words); return true; },
  async rules({ rulesOff }) { await config(rulesOff); return true; },
  async describe() { return linter.getLintDescriptions(); },
};

self.onmessage = async e => {
  const { id, op, args } = e.data;
  try { self.postMessage({ id, result: await ops[op](args || {}) }); }
  catch (err) { self.postMessage({ id, error: String((err && err.message) || err) }); }
};
self.postMessage({ id: 0, result: 'loaded' });
