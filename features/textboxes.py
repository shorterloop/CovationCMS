"""No scrollbar and no height limit on any box of text of the site: text fields are as tall as what is in them and grow while someone
types; boxes of text in the page open to their full height (assets/textboxes.js). Themes, CMS forms and fields made by scripts alike.
An element with data-keep-scroll is left alone."""
from features import _formkit as kit

CSS = ('textarea:not([data-keep-scroll],[data-keep-scroll] *){height:auto!important;max-height:none!important;overflow:hidden!important;resize:none!important}'
       '@media(scripting:none){textarea{field-sizing:content!important;min-height:6em!important}}')
MARK = 'data-cms-textboxes'


def transform_html(text, rel, env, ctx):
    if not kit.is_page(rel, text) or MARK in text:
        return text
    return kit.add_to_head(text, f'<style {MARK}>{CSS}</style><script src="/_cms/textboxes.js" defer></script>')


def pages(ctx):
    return {'_cms/textboxes.js': kit.min_js(kit.asset('textboxes.js'))}
