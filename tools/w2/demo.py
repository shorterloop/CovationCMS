"""The live demo ("Experience ShorterLoop here"), in one place.

The ?demo= value is the app's demo redemption key (frontend environment*.ts, demoToken). It is not
a secret: the link is meant to be shared. The app gives every visitor who opens it their own
passwordless demo account on their own device, then opens a read-only sample product, so the
same link works for everyone. Rotating the key in the app breaks every link that carries it:
change DEMO_TOKEN here and rebuild.

&industry=<key> skips the app's sample picker and opens that sample straight away (frontend
demo-industries.ts, DEMO_INDUSTRIES). The samples below copy the app's own list: key, card label,
fictional product name and the card's line. Keep them in step with the app.
"""
from html import escape

APP = 'https://app.shorterloop.com/'
DEMO_TOKEN = 'sl-demo-MjYqiTbn0Fn5kTR5DEo-kB97'
LABEL = 'Experience Shorter Loop'  # one label for the hero, the band and every demo button (the product is 'Shorter Loop')

# (key, label, product, line, business model) from the app's DEMO_INDUSTRIES, in its order.
SAMPLES = [
    ('expense-management', 'Finance & Spend', 'Tern Expense',
     'An expense platform for mid-market finance teams, closing the books in four days instead of nine.', 'B2B subscription'),
    ('customer-support', 'Customer Support', 'FlowDesk',
     'A support platform absorbing growing ticket volume without growing the team.', 'B2B subscription'),
    ('analytics', 'Analytics & BI', 'Lumen',
     'An analytics tool letting anyone ask a question in plain language and trust the answer.', 'B2B subscription'),
    ('workforce-management', 'Workforce & HR', 'Seam',
     'A scheduling platform for shift-based workforces, cutting an eleven-hour planning week to under five.', 'B2B subscription'),
    ('developer-platform', 'Developer Platforms', 'Relay',
     'A messaging API priced by usage, turning free-tier sign-ups into enterprise contracts.', 'Usage-based'),
    ('home-services', 'Home Services', 'Hearth',
     'A marketplace matching homeowners with vetted local tradespeople, city by city.', 'Marketplace'),
    ('ecommerce', 'Home & Garden', 'Basil & Bloom',
     'A direct-to-consumer gardening brand growing repeat orders without leaning on discounts.', 'E-commerce'),
    ('health-fitness', 'Health & Fitness', 'Cadence',
     'A fitness subscription app turning free trials into members who are still training in March.', 'B2C subscription'),
]

# The business model each sample is filed under, and what the app says about each model (frontend
# demo-industries.ts, DEMO_INDUSTRY_GROUPS: label, the numbers it is run by, how it makes money).
GROUP_OF = {'expense-management': 'saas', 'customer-support': 'saas', 'analytics': 'saas', 'workforce-management': 'saas',
            'developer-platform': 'usage', 'health-fitness': 'subscription', 'home-services': 'marketplace',
            'ecommerce': 'ecommerce'}
GROUPS = {
    'saas': ('B2B SaaS', 'MRR, ARR, churn, CAC',
             'Businesses pay every month or year for software, and growth comes from renewals and upgrades.'),
    'usage': ('Usage-based', 'Priced by how much customers use',
              'Customers pay for what they use, so revenue grows as their usage does.'),
    'subscription': ('Consumer subscription', 'Monthly growth, churn, CAC',
                     'People pay monthly for an app or service, so keeping them past the first months decides everything.'),
    'marketplace': ('Marketplace', 'GMV, net revenue, retention',
                    'Buyers and sellers meet on the platform, which keeps a share of each sale.'),
    'ecommerce': ('E-commerce', 'Monthly revenue, gross margin, CAC',
                  'The business sells its own products online, so margin and repeat orders decide profit.'),
}
GROUP_ORDER = ['saas', 'usage', 'subscription', 'marketplace', 'ecommerce']

# Samples the app tags "AI" (their current work centres on AI features).
AI = {'expense-management', 'customer-support', 'analytics', 'workforce-management'}
# The sample every screenshot on this site comes from.
SHOWN = 'customer-support'


def url(industry=None):
    """The demo link; with an industry key it opens that sample without the picker."""
    u = APP + '?demo=' + DEMO_TOKEN
    return u + '&industry=' + industry if industry else u


def button(cls='btn btn-primary', label=LABEL, industry=None):
    """The demo button as the user specified it: new tab, noopener."""
    return ('<a href="%s" class="%s" target="_blank" rel="noopener">%s</a>'
            % (escape(url(industry)), cls, escape(label)))
