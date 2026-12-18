"""Helpers for working with in-page anchors (the ``#fragment`` part of a URL)."""

import re

from wagtail.fields import RichTextField, StreamField

# An HTML id can't contain whitespace, and "#" would end up doubled in the URL.
INVALID_ANCHOR_CHARS = re.compile(r"[\s#]")
_ID_ATTRIBUTE = re.compile(r"""\bid\s*=\s*["']([^"']+)["']""")


def normalize_anchor(value):
    """Trim spaces and a leading "#" so pasted values like "#faq-1" work."""
    return (value or "").strip().lstrip("#").strip()


def _collect_anchor_ids(node, found):
    """Add every anchortag value and id="..." attribute in raw content to ``found``."""
    if isinstance(node, dict):
        anchortag = node.get("anchortag")
        if isinstance(anchortag, str) and anchortag.strip():
            found.add(anchortag.strip())
        for value in node.values():
            _collect_anchor_ids(value, found)
    elif isinstance(node, list):
        for value in node:
            _collect_anchor_ids(value, found)
    elif isinstance(node, str):
        found.update(_ID_ATTRIBUTE.findall(node))


def page_anchor_ids(page):
    """
    Return the anchors on a page's published content.

    Covers every ``anchortag`` field in its StreamFields (Q&As, headings) and any
    ``id="..."`` written into raw HTML or rich text. Ids that only exist in page
    templates (not in content) aren't included.
    """
    page = page.specific
    found = set()
    for field in page._meta.get_fields():
        if isinstance(field, StreamField):
            _collect_anchor_ids(list(getattr(page, field.name).raw_data), found)
        elif isinstance(field, RichTextField):
            _collect_anchor_ids(getattr(page, field.name) or "", found)
    return found
