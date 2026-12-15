"""DataForSEO for the SEO skills: a pay-as-you-go alternative to SE Ranking (https://dataforseo.com, API v3).

The owner saves their DataForSEO API login and API password (Settings › API access at app.dataforseo.com). Both are
secrets (store.set_secret): never sent to the browser or to Claude. Claude gets one tool, `dataforseo`, that calls a live
endpoint with a JSON task; the CMS adds the credentials, sends it, and hands back the task's result, condensed the same
way as SE Ranking's answers (features/_seranking.py condense, rtk_more for further rows).

Only live endpoints (one request, one answer, priced per request) of the data APIs below, so a run cannot queue tasks or
reach account settings. Calls count against the run's data-call limit with SE Ranking's; the run keeps the cost DataForSEO
reports. Checking the balance (appendix/user_data) is free.

Only the standard library. CMS_DATAFORSEO_URL points at another server (tests only).
"""
import base64
import json
import os
import re
import urllib.error
import urllib.request

import store

URL = (os.environ.get('CMS_DATAFORSEO_URL') or 'https://api.dataforseo.com/v3/').rstrip('/') + '/'
LOGIN = 'DATAFORSEO_LOGIN'
PASSWORD = 'DATAFORSEO_PASSWORD'
TIMEOUT = 120
TOOL_NAME = 'dataforseo'

API = re.compile(r'^(?:dataforseo_labs|keywords_data|serp|backlinks|ai_optimization|on_page|domain_analytics|content_analysis)/[a-z0-9_/]+$')
LIVE = re.compile(r'/live(?:/[a-z_]+)?$')
LOCAL = re.compile(r'^(?:dataforseo_labs|keywords_data|serp)/')      # endpoints that take a market

# A Google country's location_code is 2000 + its ISO 3166 numeric code; the language is the market's main one.
MARKETS = {'us': (2840, 'en'), 'gb': (2826, 'en'), 'uk': (2826, 'en'), 'in': (2356, 'en'), 'ca': (2124, 'en'), 'au': (2036, 'en'),
           'nz': (2554, 'en'), 'ie': (2372, 'en'), 'sg': (2702, 'en'), 'za': (2710, 'en'), 'ae': (2784, 'en'), 'ph': (2608, 'en'),
           'de': (2276, 'de'), 'at': (2040, 'de'), 'ch': (2756, 'de'), 'fr': (2250, 'fr'), 'be': (2056, 'fr'), 'es': (2724, 'es'),
           'mx': (2484, 'es'), 'ar': (2032, 'es'), 'it': (2380, 'it'), 'nl': (2528, 'nl'), 'br': (2076, 'pt'), 'pt': (2620, 'pt'),
           'se': (2752, 'sv'), 'no': (2578, 'no'), 'dk': (2208, 'da'), 'fi': (2246, 'fi'), 'pl': (2616, 'pl'), 'jp': (2392, 'ja'),
           'kr': (2410, 'ko'), 'id': (2360, 'id'), 'tr': (2792, 'tr')}


class DFSError(Exception):
    def __init__(self, message, code=0):
        super().__init__(message)
        self.code = code


def creds():
    return store.secret(LOGIN) or '', store.secret(PASSWORD) or ''


def connected():
    a, b = creds()
    return bool(a and b)


def unreadable():
    return any(store.secret_unreadable(n) for n in (LOGIN, PASSWORD)) if hasattr(store, 'secret_unreadable') else False


def _clean(msg, pw=''):
    msg = str(msg or '')
    return (msg.replace(pw, '[password]') if pw else msg)[:300]


def _http(verb, path, body, login, password):
    req = urllib.request.Request(URL + path, method=verb, data=None if body is None else json.dumps(body).encode(),
                                 headers={'Authorization': 'Basic ' + base64.b64encode(f'{login}:{password}'.encode()).decode(),
                                          'Content-Type': 'application/json', 'User-Agent': 'CovationLabsCMS'})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raw = e.read() or b''
        try:
            obj = json.loads(raw)
        except ValueError:
            obj = {}
        if e.code == 401 or obj.get('status_code') == 40100:
            raise DFSError('DataForSEO did not accept the API login and password. Copy them again from app.dataforseo.com › API access.', 401)
        if e.code == 402 or obj.get('status_code') in (40200, 40210):
            raise DFSError('The DataForSEO balance is too low. Add funds at app.dataforseo.com.', 402)
        raise DFSError(f'DataForSEO answered {e.code}: {_clean(obj.get("status_message") or raw[:200].decode("utf-8", "replace"), password)}', e.code)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise DFSError(f'DataForSEO could not be reached: {_clean(getattr(e, "reason", e), password)}', 502)
    try:
        obj = json.loads(raw)
    except ValueError:
        raise DFSError('DataForSEO sent an answer that is not JSON.', 502)
    code = obj.get('status_code')
    if code in (40100, 40101):
        raise DFSError('DataForSEO did not accept the API login and password. Copy them again from app.dataforseo.com › API access.', 401)
    if code in (40200, 40210):
        raise DFSError('The DataForSEO balance is too low. Add funds at app.dataforseo.com.', 402)
    if code != 20000:
        raise DFSError(f'DataForSEO: {_clean(obj.get("status_message"), password)} ({code})', 400)
    return obj


def _task(obj):
    tasks = obj.get('tasks') if isinstance(obj.get('tasks'), list) else []
    return tasks[0] if tasks and isinstance(tasks[0], dict) else {}


def balance(login=None, password=None):
    """The account's balance in USD (appendix/user_data: free). {'balance', 'login'}."""
    if login is None:
        login, password = creds()
    if not (login and password):
        raise DFSError('Connect DataForSEO first.', 400)
    t = _task(_http('GET', 'appendix/user_data', None, login, password))
    res = (t.get('result') or [{}])[0] or {}
    money = res.get('money') if isinstance(res.get('money'), dict) else {}
    b = money.get('balance')
    return {'balance': round(b, 2) if isinstance(b, (int, float)) else None, 'login': str(res.get('login') or login)}


def check_endpoint(endpoint):
    """The endpoint as it is sent, or a reason it is not allowed."""
    ep = str(endpoint or '').strip().strip('/').lower()
    ep = re.sub(r'^(?:https?://[^/]+)?/?v3/', '', ep)
    if ep == 'appendix/user_data':
        return ep, ''
    if not API.match(ep) or '..' in ep:
        return ep, 'Not an allowed DataForSEO endpoint. Use a path such as dataforseo_labs/google/ranked_keywords/live.'
    if not LIVE.search(ep):
        return ep, 'Only live endpoints are available (the path ends in /live, /live/advanced or /live/regular): no task_post or tasks_ready.'
    return ep, ''


def with_market(ep, params, country):
    p = dict(params) if isinstance(params, dict) else {}
    if LOCAL.match(ep) and not any(k in p for k in ('location_code', 'location_name', 'location_coordinate')):
        code, lang = MARKETS.get(str(country or 'us').lower(), MARKETS['us'])
        p['location_code'] = code
        if not any(k in p for k in ('language_code', 'language_name')):
            p['language_code'] = lang
    return p


def call(endpoint, params, country='us'):
    """One live task. (result JSON text, cost in USD, error?). DFSError for the account (credentials, balance, network)."""
    ep, why = check_endpoint(endpoint)
    if why:
        return why, 0.0, True
    login, password = creds()
    if not (login and password):
        raise DFSError('Connect DataForSEO first.', 400)
    if ep == 'appendix/user_data':
        return json.dumps(balance(login, password)), 0.0, False
    obj = _http('POST', ep, [with_market(ep, params, country)], login, password)
    t = _task(obj)
    cost = obj.get('cost') if isinstance(obj.get('cost'), (int, float)) else 0.0
    if t.get('status_code') != 20000:
        return f'DataForSEO: {_clean(t.get("status_message"), password)} ({t.get("status_code")})', cost, True
    return json.dumps(t.get('result') or [], ensure_ascii=False), cost, False


TOOL = {
    'name': TOOL_NAME,
    'description': ('Call one DataForSEO live endpoint (API v3) with one task, for keyword, ranking, competitor, backlink, SERP and '
                    'AI search data. The answer is the task\'s result, condensed ([rtk] notes say how to read more rows with rtk_more). '
                    'Each call costs the owner money: one call per need, small limits (10-100), filters where the endpoint takes them. '
                    'location_code and language_code default to the run\'s market for dataforseo_labs, keywords_data and serp. '
                    'endpoint "appendix/user_data" returns the balance, free.'),
    'input_schema': {'type': 'object', 'properties': {
        'endpoint': {'type': 'string', 'description': 'The path after /v3/, e.g. dataforseo_labs/google/ranked_keywords/live'},
        'params': {'type': 'object', 'description': 'The task\'s fields, e.g. {"target": "example.com", "limit": 50}'}},
        'required': ['endpoint']},
}

# What the skills call SE Ranking's Data API tools, and the DataForSEO endpoint for each.
MAP = """Where the skill names an SE Ranking tool, use the dataforseo tool with this endpoint instead:
  DATA_getSubscription: appendix/user_data (free)
  DATA_getDomainOverview*, DATA_getDomainOverviewWorldwide: dataforseo_labs/google/domain_rank_overview/live {target}
  DATA_getDomainKeywords: dataforseo_labs/google/ranked_keywords/live {target, limit, order_by:["keyword_data.keyword_info.search_volume,desc"]}
  DATA_getDomainCompetitors: dataforseo_labs/google/competitors_domain/live {target, limit}
  DATA_getDomainKeywordsComparison (gaps): dataforseo_labs/google/domain_intersection/live {target1, target2, intersections:false for keywords only target2 ranks for}
  DATA_getDomainPages: dataforseo_labs/google/relevant_pages/live {target, limit}
  DATA_getKeywordsOverview, search volume, difficulty: dataforseo_labs/google/keyword_overview/live {keywords:[...]}; difficulty alone: dataforseo_labs/google/bulk_keyword_difficulty/live; intent: dataforseo_labs/google/search_intent/live
  DATA_getRelatedKeywords: dataforseo_labs/google/related_keywords/live {keyword, depth:1, limit}
  DATA_getSimilarKeywords: dataforseo_labs/google/keyword_ideas/live {keywords:[...], limit}
  DATA_getLongTailKeywords: dataforseo_labs/google/keyword_suggestions/live {keyword, limit}
  DATA_getKeywordQuestions: dataforseo_labs/google/keyword_suggestions/live {keyword, limit, filters:["keyword","regex","^(how|what|why|when|where|who|which|can|does|do|is|are|should) "]}
  DATA_getSerpResults, DATA_getAiOverview: serp/google/organic/live/advanced {keyword, depth:10} (the AI Overview is the item of type ai_overview); AI Mode: serp/google/ai_mode/live/advanced {keyword}
  DATA_getDomainAds*: serp/google/organic/live/advanced (items of type paid)
  DATA_getBacklinksSummary: backlinks/summary/live {target}
  DATA_getAllBacklinks, new and lost backlinks: backlinks/backlinks/live {target, limit, mode:"as_is", filters on first_seen or is_lost}
  DATA_getBacklinksRefDomains: backlinks/referring_domains/live {target, limit}
  DATA_getBacklinksAnchors: backlinks/anchors/live {target, limit}
  DATA_getAiSearchOverview, DATA_getAiSearchPromptsByTarget, DATA_getAiSearchPromptsByBrand: ai_optimization/llm_mentions/search_mentions/live {target:[{"domain":"example.com"}] or [{"keyword":"Brand"}], platform:"google" (AI Overviews) or "chat_gpt", location_code, language_code, limit}
  DATA_getAiSearchLeaderboard: ai_optimization/llm_mentions/top_domains/live {target:[{"keyword":"<topic>"}], platform, location_code, language_code}
  What one AI engine answers to a prompt: ai_optimization/chat_gpt/llm_responses/live {user_prompt, model_name} (also perplexity, gemini, claude)
  PROJECT_* (SE Ranking projects, its rank tracker and site audits): not available; positions come from serp/google/organic/live/advanced."""
