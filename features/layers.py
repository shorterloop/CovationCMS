"""Layers in the page editor (admin/editor-layers.js). Editors may name a part (data-cms-name="Pricing cards") and lock it
against accidental edits (data-cms-lock). Both live in the draft only: published pages and the preview never carry them.
Showing or hiding a part per device uses classes (cms-hide-desktop, cms-hide-tablet, cms-hide-phone) and a small
<style data-cms-style="layers"> the editor keeps in the page itself, so nothing else is needed here."""
import re

EDITOR_ATTR = re.compile(r'\s+data-cms-(?:name|lock)(?:\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s"\'=<>`]+))?(?=[\s/>])', re.I)
TAG = re.compile(r'<[a-zA-Z][\w:-]*(?:[^<>"\']|"[^"]*"|\'[^\']*\')*>')


def strip_editor_marks(text):
    if 'data-cms-name' not in text and 'data-cms-lock' not in text:
        return text
    return TAG.sub(lambda m: EDITOR_ATTR.sub('', m.group(0)) if 'data-cms-' in m.group(0) else m.group(0), text)


def transform_html(text, rel, env, ctx):
    return strip_editor_marks(text)
