"""
Anchor aliases: keep old ``#fragment`` links working after an anchor is renamed.

Browsers never send the ``#...`` part of a URL to the server, so a redirect can't
map ``/faqs/#old-name`` to ``/faqs/#new-name``. Instead, each page with aliases
gets a small JSON map of old name -> new name (see templatetags/anchor_alias_tags.py),
and js/anchor_aliases.js swaps the fragment in the browser when the old name no
longer matches anything on the page.

Aliases are kept in one central list rather than on the page or question blocks,
so they're easy to review and delete once the old links no longer matter.
"""

import re

from django.core.exceptions import ValidationError
from django.db import models
from wagtail.admin.panels import FieldPanel
from wagtail.fields import RichTextField, StreamField
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

# An HTML id can't contain whitespace, and "#" would end up doubled in the URL.
_INVALID_ANCHOR_CHARS = re.compile(r"[\s#]")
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


class AnchorAlias(models.Model):
    page = models.ForeignKey(
        "wagtailcore.Page",
        on_delete=models.CASCADE,
        related_name="anchor_aliases",
        help_text="The page the old and new anchors are on.",
    )
    old_anchor = models.CharField(
        max_length=255,
        help_text='The anchor that old links use, without the "#". '
        "It must no longer exist on the page.",
    )
    new_anchor = models.CharField(
        max_length=255,
        help_text='The anchor to send visitors to instead, without the "#".',
    )
    note = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional. Why the alias exists, to help decide later when it can be deleted.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    panels = [
        FieldPanel("page"),
        FieldPanel("old_anchor"),
        FieldPanel("new_anchor"),
        FieldPanel("note"),
    ]

    class Meta:
        verbose_name = "Anchor alias"
        verbose_name_plural = "Anchor aliases"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["page", "old_anchor"],
                name="unique_anchor_alias_old_anchor_per_page",
                violation_error_message="This page already has an alias for that old anchor.",
            ),
        ]

    def __str__(self):
        return f"#{self.old_anchor} → #{self.new_anchor}"

    def clean(self):
        super().clean()
        self.old_anchor = normalize_anchor(self.old_anchor)
        self.new_anchor = normalize_anchor(self.new_anchor)

        errors = {}
        for name in ("old_anchor", "new_anchor"):
            if _INVALID_ANCHOR_CHARS.search(getattr(self, name)):
                errors[name] = 'Anchors can\'t contain spaces or "#".'
        if not errors and self.old_anchor and self.old_anchor == self.new_anchor:
            errors["new_anchor"] = "The new anchor must be different from the old one."
        if (
            "old_anchor" not in errors
            and self.old_anchor
            and self.page_id
            and self.old_anchor in page_anchor_ids(self.page)
        ):
            errors["old_anchor"] = (
                "This anchor still exists on the page, so links to it already work "
                "and the alias would never be used."
            )
        if errors:
            raise ValidationError(errors)

    def new_anchor_on_page(self):
        """List column: whether the target still exists, e.g. after a question is renamed."""
        return "Yes" if self.new_anchor in page_anchor_ids(self.page) else "Not found"

    new_anchor_on_page.short_description = "New anchor on page?"  # type: ignore[attr-defined]


class AnchorAliasViewSet(SnippetViewSet):
    model = AnchorAlias
    icon = "link"
    menu_label = "Anchor aliases"
    list_display = [
        "__str__",
        "page",
        "new_anchor_on_page",
        "note",
        "created_at",
    ]
    ordering = ["-created_at"]


register_snippet(AnchorAliasViewSet)
