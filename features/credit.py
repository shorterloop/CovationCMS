"""The credit line in every page's source: who built the site's CMS, with a link back to covationlabs.com.

Every page the CMS serves or publishes carries two things that visitors never see on the page itself:

    <meta name="generator" content="Covation Labs CMS">
    <!--! Built with Covation Labs CMS: https://covationlabs.com -->

The generator tag is the standard way a site says which software made it (WordPress, Hugo and Wix do the same),
and the comment is the backlink to the project for anyone reading the source. The comment starts with <!--! so the
minifier (perf.py) keeps it. A page that already has a generator tag keeps its own, and nothing is added twice.
"""
import re

NAME = 'Covation Labs CMS'
URL = 'https://covationlabs.com'
COMMENT = f'<!--! Built with {NAME}: {URL} -->'
META = f'<meta name="generator" content="{NAME}">'

HEAD = re.compile(r'<head\b[^>]*>(?:\s*<meta\s+charset\s*=[^>]*>)?', re.I)   # after <meta charset>, which stays first
GENERATOR = re.compile(r'<meta\b[^>]*\bname\s*=\s*["\']?generator\b', re.I)


def credit(text):
    """The page with the generator tag and the backlink comment at the top of its <head>."""
    m = HEAD.search(text)
    if not m:
        return text
    add = ''
    if COMMENT not in text:
        add += COMMENT
    if not GENERATOR.search(text):
        add += META
    if not add:
        return text
    return text[:m.end()] + add + text[m.end():]


def transform_html(text, rel, env, ctx):
    if env == 'preview':
        return text
    try:
        return credit(text)
    except Exception:
        return text
