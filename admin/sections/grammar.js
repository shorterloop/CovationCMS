// Spelling and grammar in every admin screen: SEO titles and descriptions, form labels and messages, FAQ answers,
// cookie banner words, alt text… (fields that hold addresses, keys or code are left alone). The checker loads the
// first time someone writes in a field. Also the "Spelling and grammar" screen under You.
import { attachGrammar, grammarVersion, setGrammarUser } from '../grammar/index.js';
import { settingsBox } from '../grammar/ui.js';

const root = document.getElementById('root');
if (root) attachGrammar(root);

const ICON = '<path d="M4 7V5h10v2M9 5v12M7 17h4"/><path d="m13 15 2.5 2.5L21 12"/>';

function view(main, { header, me }) {
  setGrammarUser(me && me.user);
  header(main, 'Spelling and grammar', 'Problems are underlined as you write, in the page editor, the blog and every text field. Click an underline for fixes.');
  const card = document.createElement('section');
  card.className = 'card';
  card.innerHTML = `<div class="card__head"><h2>Your settings</h2></div><div class="card__body"></div>`;
  card.querySelector('.card__body').append(settingsBox());
  main.append(card);
  const how = document.createElement('section');
  how.className = 'card';
  how.innerHTML = `<div class="card__head"><h2>How it works</h2></div><div class="card__body"><ul class="ai-where">
    <li><strong>Red</strong> underlines are spelling, <strong>blue</strong> are grammar, <strong>grey dots</strong> are style and punctuation.</li>
    <li>Click an underline (or press Option+Enter on it) to see what is wrong, pick a fix, ignore it or add the word to your dictionary.</li>
    <li>When Claude is set up, <strong>Improve with AI</strong> suggests a corrected sentence; nothing changes until you choose “Use this”.</li>
    <li>In the page editor, <strong>Spelling</strong> in the top bar lists every problem on the page.</li>
    <li>Checking runs in your browser (${grammarVersion}, open source). The first check downloads the checker once, about 8 MB.</li></ul></div>`;
  main.append(how);
}

export default [{ id: 'grammar', label: 'Spelling and grammar', group: 'You', order: 20, perm: 'site.view', icon: ICON, view }];
