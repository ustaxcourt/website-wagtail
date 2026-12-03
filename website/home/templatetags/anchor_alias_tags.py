from django import template
from wagtail.models import Page

from home.models.snippets.anchor_alias import AnchorAlias

register = template.Library()


@register.inclusion_tag("includes/anchor_aliases.html", takes_context=True)
def anchor_aliases(context):
    """
    Render the current page's anchor aliases for js/anchor_aliases.js.

    Renders nothing on pages without aliases, and on non-page views.
    """
    page = context.get("page")
    if not isinstance(page, Page) or not page.pk:
        return {"aliases": None}
    aliases = dict(
        AnchorAlias.objects.filter(page=page).values_list("old_anchor", "new_anchor")
    )
    return {"aliases": aliases or None}
