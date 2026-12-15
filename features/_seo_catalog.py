"""The SEO skills catalogue: what each bundled SE Ranking skill makes, what it asks for and what it needs.

The skills themselves are in ai-skills/<name>/ (MIT, github.com/seranking/seo-skills); this file only describes them for
the admin (features/seoskills.py, admin/sections/seoskills.js). Fields a run form can show:

  domain       the site to analyse (defaults to this site's own address)
  url          one page address
  keywords     keywords or a topic, one per line
  competitors  competitor domains, one per line
  country      market, two letters (default us)
  city         city or region, for local work
  brand        brand or business name
  mode         a sub-command the skill knows (drift: baseline / compare / history; crawl: scrape / map / crawl / search)
  notes        anything else, in plain words

needs: 'seranking' (the SE Ranking API key), 'google' (Search Console or PageSpeed connected in Google insights),
'planable' (posts are written as drafts to copy: Planable cannot be connected here).
fixes: the run reports problems on pages of this site, which can be fixed from the run (automatically or by hand).
"""

GROUPS = [
    ('audit', 'Audit and fix', 'Find what holds pages back on this site, then fix it here.'),
    ('content', 'Keywords and content', 'What to write next, and briefs a writer can start from.'),
    ('links', 'Links and competitors', 'Who links to whom, and where competitors win.'),
    ('ai', 'AI search', 'How often ChatGPT, Perplexity, Gemini and Google AI cite you.'),
    ('plan', 'Plans and reports', 'Roadmaps, proposals and API recipes.'),
    ('social', 'Social campaigns', 'Posts built from search data, written as drafts.'),
]

SKILLS = {
    # ---- audit and fix
    'seo-technical-audit': {'group': 'audit', 'title': 'Technical audit', 'fixes': True, 'needs': ['seranking'],
                            'summary': 'Crawlability, indexing, security, mobile and structured data, with the top 10 fixes ranked by impact and effort.',
                            'fields': {'domain': True, 'country': False, 'notes': False}, 'writes': True},
    'seo-page': {'group': 'audit', 'title': 'Page review', 'fixes': True, 'needs': ['seranking'],
                 'summary': 'What one page ranks for and earns, with a keep, refresh, merge or remove verdict.',
                 'fields': {'url': True, 'keywords': False, 'country': False, 'notes': False}},
    'seo-schema': {'group': 'audit', 'title': 'Structured data', 'fixes': True, 'needs': [],
                   'summary': 'Finds, checks and writes JSON-LD for a page: Article, Product, LocalBusiness, FAQ and breadcrumbs.',
                   'fields': {'url': True, 'notes': False}},
    'seo-images': {'group': 'audit', 'title': 'Image SEO', 'fixes': True, 'needs': [],
                   'summary': 'Alt text, WebP and AVIF, srcset, lazy loading, layout shift and image schema, with markup to paste.',
                   'fields': {'url': True, 'notes': False}},
    'seo-content-audit': {'group': 'audit', 'title': 'Content audit (E-E-A-T)', 'fixes': True, 'needs': ['seranking'],
                          'summary': 'A 60-point E-E-A-T and 30-point citation audit of one article, with a publish verdict.',
                          'fields': {'url': True, 'keywords': True, 'country': False, 'notes': False}},
    'seo-geo': {'group': 'audit', 'title': 'AI citations for a page (GEO)', 'fixes': True, 'needs': ['seranking'],
                'summary': 'Where a page is cited in AI answers, and how to make its passages easier to quote.',
                'fields': {'url': True, 'keywords': False, 'country': False, 'notes': False}},
    'seo-sxo': {'group': 'audit', 'title': 'Search experience (SXO)', 'fixes': True, 'needs': ['seranking'],
                'summary': 'Reads the results page backwards to find page-type mismatches, and sketches the page that would win.',
                'fields': {'url': True, 'keywords': True, 'country': False, 'notes': False}},
    'seo-hreflang': {'group': 'audit', 'title': 'Languages and regions (hreflang)', 'fixes': True, 'needs': ['seranking'],
                     'summary': 'Checks language codes, return tags, x-default and canonicals across pages and the sitemap.',
                     'fields': {'domain': True, 'notes': False}, 'writes': True},
    'seo-sitemap': {'group': 'audit', 'title': 'Sitemap check', 'fixes': True, 'needs': ['seranking'],
                    'summary': 'Pages missing from the sitemap, orphans, broken entries and lastmod problems.',
                    'fields': {'domain': True, 'notes': False}},
    'seo-local': {'group': 'audit', 'title': 'Local SEO', 'fixes': True, 'needs': ['seranking'],
                  'summary': 'Business profile signals, name-address-phone consistency, local intent on the page, citations and the local pack.',
                  'fields': {'domain': True, 'keywords': True, 'city': True, 'country': False, 'brand': False, 'notes': False}, 'writes': True},
    'seo-drift': {'group': 'audit', 'title': 'SEO drift (before and after)', 'fixes': True, 'needs': ['seranking'],
                  'summary': 'Takes a baseline, then compares: what broke in authority, traffic, keywords, links and the page itself.',
                  'fields': {'domain': True, 'mode': True, 'notes': False}, 'modes': ['baseline', 'compare', 'history']},
    'seo-firecrawl': {'group': 'audit', 'title': 'Crawl and scrape', 'fixes': False, 'needs': [],
                      'summary': 'Raw HTML, JSON-LD, social tags and a page map for any address, through the CMS\'s own fetcher.',
                      'fields': {'url': True, 'mode': False, 'notes': False}, 'modes': ['scrape', 'map', 'crawl', 'search']},
    'seo-google': {'group': 'audit', 'title': 'Google data', 'fixes': True, 'needs': ['google'],
                   'summary': 'Search Console clicks and queries, URL inspection and PageSpeed, read through Google insights.',
                   'fields': {'domain': True, 'notes': False}},
    # ---- keywords and content
    'seo-content-brief': {'group': 'content', 'title': 'Content brief', 'needs': ['seranking'],
                          'summary': 'A writer-ready brief: keyword, titles, outline, gaps in the top results, internal links and the AI angle.',
                          'fields': {'domain': True, 'keywords': False, 'country': False, 'notes': False}},
    'seo-keyword-cluster': {'group': 'content', 'title': 'Keyword clusters', 'needs': ['seranking'],
                            'summary': 'Groups keywords by intent into a pillar and spokes, with an H1 and H2s for each page.',
                            'fields': {'keywords': True, 'country': False, 'notes': False}},
    'seo-keyword-niche': {'group': 'content', 'title': 'Long-tail niches', 'needs': ['seranking'],
                          'summary': 'Long-tail and question keywords turned into a content plan with templates and quality gates.',
                          'fields': {'keywords': True, 'country': False, 'notes': False}},
    'seo-competitor-gap-analysis': {'group': 'content', 'title': 'Keyword gap', 'needs': ['seranking'],
                                    'summary': 'Keywords competitors rank for and you do not, filtered by intent, volume and difficulty.',
                                    'fields': {'domain': True, 'competitors': False, 'country': False, 'notes': False}},
    'seo-competitor-pages': {'group': 'content', 'title': 'Comparison pages', 'needs': ['seranking'],
                             'summary': '"X vs Y" and "alternatives to X" pages with a feature table, schema and a fair verdict.',
                             'fields': {'brand': True, 'competitors': True, 'keywords': False, 'country': False, 'notes': False}},
    'seo-agency-landing-page': {'group': 'content', 'title': 'Agency landing page', 'needs': ['seranking'],
                                'summary': 'A lead-generation page for an SEO agency with a free-audit offer, built on real niche data.',
                                'fields': {'brand': True, 'keywords': True, 'domain': False, 'notes': False}},
    # ---- links and competitors
    'seo-backlink-gap': {'group': 'links', 'title': 'Backlink gap', 'needs': ['seranking'],
                         'summary': 'Sites that link to several competitors but not to you, with authority and outreach angles.',
                         'fields': {'domain': True, 'competitors': True, 'notes': False}},
    'seo-backlinks-profile': {'group': 'links', 'title': 'Backlink profile', 'needs': ['seranking'],
                              'summary': 'Authority spread, anchors, IP concentration, growth and links worth disavowing.',
                              'fields': {'domain': True, 'notes': False}},
    'seo-ads': {'group': 'links', 'title': 'Paid search intelligence', 'needs': ['seranking'],
                'summary': 'Who bids on what, their ad copy, and a shortlist of keywords worth bidding on.',
                'fields': {'domain': False, 'keywords': False, 'country': False, 'notes': False}},
    'seo-subdomain': {'group': 'links', 'title': 'Subdomains', 'needs': ['seranking'],
                      'summary': 'Which subdomain owns which topic, where they compete, and whether to merge or split.',
                      'fields': {'domain': True, 'notes': False}},
    # ---- AI search
    'seo-ai-search-share-of-voice': {'group': 'ai', 'title': 'AI search share of voice', 'needs': ['seranking'],
                                     'summary': 'How often ChatGPT, Perplexity, Gemini, AI Overviews and AI Mode mention you against competitors.',
                                     'fields': {'domain': True, 'brand': True, 'competitors': True, 'country': False, 'notes': False}},
    # ---- plans and reports
    'seo-plan': {'group': 'plan', 'title': '90-day SEO plan', 'needs': ['seranking'],
                 'summary': 'A phased roadmap with owners, metrics and a critical path, built from the other skills\' findings.',
                 'fields': {'domain': True, 'competitors': False, 'country': False, 'notes': False},
                 'with': ['seo-competitor-gap-analysis', 'seo-ai-search-share-of-voice', 'seo-technical-audit', 'seo-drift']},
    'client-onboarding-proposal': {'group': 'plan', 'title': 'Client proposal', 'needs': ['seranking', 'planable'],
                                   'summary': 'A data-backed onboarding proposal for a new client: SEO, AI search and social.',
                                   'fields': {'domain': True, 'brand': True, 'competitors': True, 'country': False, 'notes': False}, 'writes': True},
    'seo-ai-social-report': {'group': 'plan', 'title': 'Monthly search and social report', 'needs': ['seranking', 'planable'],
                             'summary': 'One report across rankings, AI-search visibility and social, for a period you choose.',
                             'fields': {'domain': True, 'brand': True, 'competitors': False, 'country': False, 'notes': False}},
    'seo-api': {'group': 'plan', 'title': 'SE Ranking API recipes', 'needs': ['seranking'],
                'summary': 'Which SE Ranking endpoints do a job, what it costs, and code to paste (cURL, Python, TypeScript).',
                'fields': {'notes': True}, 'writes': True},
    # ---- social
    'seo-gaps-to-social-campaign': {'group': 'social', 'title': 'Search gaps to social posts', 'needs': ['seranking', 'planable'],
                                    'summary': 'Keyword gaps, competitor wins and questions turned into a campaign of posts.',
                                    'fields': {'domain': True, 'competitors': False, 'country': False, 'notes': False}},
    'ai-search-gaps-to-social-campaign': {'group': 'social', 'title': 'AI-search gaps to social posts', 'needs': ['seranking', 'planable'],
                                          'summary': 'Prompts where AI assistants skip you, turned into posts that earn citations.',
                                          'fields': {'domain': True, 'brand': True, 'competitors': True, 'country': False, 'notes': False}, 'writes': True},
    'site-audit-to-social-distribution': {'group': 'social', 'title': 'Weak pages to rewrites and posts', 'fixes': True, 'needs': ['seranking', 'planable'],
                                          'summary': 'Weak pages and audit issues, rewritten copy to approve, and posts that support them.',
                                          'fields': {'domain': True, 'notes': False}, 'writes': True},
    'local-gmb-visibility': {'group': 'social', 'title': 'Local rankings and posts', 'needs': ['seranking', 'planable'],
                             'summary': 'City-level rank tracking with local posts and Google Business Profile updates.',
                             'fields': {'domain': True, 'city': True, 'keywords': True, 'notes': False}, 'writes': True},
    # ---- tracking (features/_seo_track.py): not in the catalogue, run from SEO skills › Tracking with the seo-api skill attached
    'gsc-opportunities': {'group': 'track', 'hidden': True, 'direct': True, 'title': 'Search Console opportunities', 'fixes': True, 'needs': ['google'],
                          'summary': 'Searches close to page one, pages seen but not clicked, two pages competing for one search, pages losing clicks.',
                          'fields': {}},
    'seo-monitor': {'group': 'track', 'hidden': True, 'title': 'Rank and backlink tracking', 'fixes': True, 'needs': ['seranking'],
                    'summary': 'Organic traffic, keywords and positions, authority, backlinks and referring domains, tracked keywords and competitors.',
                    'fields': {'domain': True, 'country': False, 'keywords': False, 'competitors': False},
                    'attach': ['seo-api'],
                    'tools': ['DATA_getSubscription', 'DATA_getDomainOverviewWorldwide', 'DATA_getDomainOverviewDatabases', 'DATA_getDomainKeywords',
                              'DATA_getBacklinksSummary', 'DATA_getDomainAuthority', 'DATA_getDomainCompetitors',
                              'DATA_listNewLostReferringDomains', 'DATA_getNewLostRefDomainsCount']},
    'seo-rank-tracker': {'group': 'track', 'hidden': True, 'title': 'Rank tracker', 'fixes': True, 'writes': True, 'needs': ['seranking'],
                         'summary': 'Daily Google positions of the tracked keywords on desktop and mobile, in a country or city, with SERP features.',
                         'fields': {'domain': True, 'country': False, 'city': False, 'mode': False, 'keywords': False},
                         'modes': ['desktop', 'mobile', 'desktop and mobile'], 'attach': ['seo-api'],
                         'tools': ['DATA_getSubscription', 'PROJECT_listProjects', 'PROJECT_createProject', 'PROJECT_getSearchEngines', 'PROJECT_addSearchEngine',
                                   'PROJECT_getAvailableRegions', 'PROJECT_getAvailableSearchEngines', 'PROJECT_getGoogleLanguages', 'PROJECT_listKeywords',
                                   'PROJECT_addKeywords', 'PROJECT_runPositionCheck', 'PROJECT_getPositionHistory', 'PROJECT_getCheckDates', 'PROJECT_getKeywordStats',
                                   'PROJECT_getCompetitorPositions']},
    'keyword-explorer': {'group': 'track', 'hidden': True, 'title': 'Keyword explorer', 'fixes': False, 'needs': ['seranking'],
                         'summary': 'Keyword ideas for a seed keyword with volume, difficulty, cost per click, intent, trend and the top 10.',
                         'fields': {'keywords': True, 'country': False}, 'attach': ['seo-api'],
                         'tools': ['DATA_getSubscription', 'DATA_getRelatedKeywords', 'DATA_getSimilarKeywords', 'DATA_getKeywordQuestions',
                                   'DATA_getLongTailKeywords', 'DATA_getSerpResults']},
    'ai-visibility': {'group': 'track', 'hidden': True, 'title': 'AI search visibility', 'fixes': True, 'needs': ['seranking'],
                      'summary': 'Share of voice, mentions and citations in ChatGPT, Perplexity, Gemini, AI Overviews and AI Mode, over time.',
                      'fields': {'domain': True, 'country': False, 'brand': False, 'competitors': False}, 'attach': ['seo-api'],
                      'tools': ['DATA_getSubscription', 'DATA_getAiSearchOverview', 'DATA_getAiSearchLeaderboard', 'DATA_getAiSearchPromptsByTarget',
                                'DATA_getAiSearchPromptsByBrand', 'DATA_getAiSearchBrand', 'DATA_getAiSearch', 'DATA_getAiOverview',
                                'DATA_getAiOverviewLeaderboard', 'DATA_getAiPromptsByTarget']},
}

FIELD_LABELS = {'domain': 'Website', 'url': 'Page address', 'keywords': 'Keywords or topic', 'competitors': 'Competitors',
                'country': 'Country', 'city': 'City or region', 'brand': 'Brand or business name', 'mode': 'What to do',
                'notes': 'Anything else'}
FIELD_HINTS = {'domain': 'example.com', 'url': 'https://example.com/page/', 'keywords': 'One per line',
               'competitors': 'One domain per line', 'country': 'Two letters, such as us, gb, de', 'city': 'Brooklyn, NY',
               'brand': 'As people search for it', 'notes': 'Goals, limits, what to focus on'}
