"""Facts for AI apps (features/facts.py): see them, and add or change one through the admin's own API."""
from features import facts
from features._mcp_tools import LIST, STR, ToolError, tool


@tool('list_facts', 'List facts', 'Named values kept in one place, such as the price, with the pages that show each and the pages that say the same value by hand. '
      'To show one in a page, put <span data-cms-fact="ID"></span> among its words with edit_page: the value is filled in. Use the fact and never type its value where there is one. '
      'Facts work in the words of pages, not in posts, titles, descriptions or structured data.')
def list_facts(s, a):
    rows = s.api('GET', 'facts', {'where': '1'})['facts']
    return {'facts': [{'id': f['id'], 'name': f['name'], 'value': f['value'], 'note': f.get('note', ''), 'on': [p['path'] for p in f['on']],
                       'typed_by_hand_on': [p['path'] for p in f['typed']], 'in_titles_or_code_of': [p['path'] for p in f['hidden']],
                       'an_old_value_still_on': [p['path'] for p in f['old']],
                       **({'follows': f['source'], 'source_error': (f.get('check') or {}).get('error', ''), 'waits_because': (f.get('check') or {}).get('held', '')} if f.get('source') else {}),
                       'environments': [{'id': e['env'], 'shows_another_value_on': [p['path'] for p in e['behind']],
                                         'publish_these_pages_first': [p['path'] for p in e['missing']]} for e in f['envs']]} for f in rows]}


@tool('set_fact', 'Add or change a fact', 'Without id a new one, which needs name and value; with id a change to that one. One that follows a source (list_facts) changes at the source, then with check_facts. A new value goes into every page of the drafts that shows the fact; '
      'visitors see it once those pages, or only the value with publish_facts, are published. Say which pages will change before you change one.',
      {'id': {**STR, 'description': 'Only to change this one, from list_facts.'}, 'name': {**STR, 'description': 'What people who work on the site call it, such as Plan price, yearly.'},
       'value': {**STR, 'description': f'Plain words, at most {facts.MAX_VALUE} characters.'}, 'note': {**STR, 'description': 'Where it comes from, or when to check it.'}},
      (), 'write', 'facts.manage')
def set_fact(s, a):
    r = s.api('POST', 'facts/save', body=a)
    return {'saved': True, **r['fact'], 'changed_pages': r['pages'], 'an_old_value_still_on': [p['path'] for p in r['old']]}


@tool('check_facts', 'Check the sources of facts', 'Read the Stripe prices and spreadsheet cells that facts follow now, instead of at the next quarter of an hour, and put new values into the drafts. '
      'Use it after changing a price in Stripe. A fact a person set to publish by itself goes live with this.', {'id': {**STR, 'description': 'Only this fact.'}}, (), 'write', 'facts.manage', open_world=True)
def check_facts(s, a):
    return s.api('POST', 'facts/check', body=a)


@tool('publish_facts', 'Publish only the value of facts', 'Put the current value of facts on environments, in the pages there that already show them. Nothing else that waits in the drafts goes out. '
      'If production is among them, visitors see it: tell the person the value and the pages first, and wait for a yes. Pages that list_facts gives as publish_these_pages_first need an ordinary publish once.',
      {'ids': {**LIST, 'description': 'From list_facts.'}, 'environments': {**LIST, 'description': 'Ids from get_site. Name each one you mean.'}},
      ['ids', 'environments'], 'publish', 'publish', destructive=True, open_world=True)
def publish_facts(s, a):
    if not a['environments']:
        raise ToolError('environments is empty. Name where the value should go.')
    return s.api('POST', 'facts/publish', body={'ids': a['ids'], 'envs': a['environments']})
