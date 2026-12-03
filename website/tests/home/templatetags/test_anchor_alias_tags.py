"""Tests for home/templatetags/anchor_alias_tags.py."""

import json

import pytest
from django.template import Context, Template
from django.test import Client, override_settings
from wagtail.models import Page, Site

from home.models import AnchorAlias
from tests.home.models.snippets.test_anchor_alias import make_alias, make_page

pytestmark = pytest.mark.django_db


def render(page):
    template = Template("{% load anchor_alias_tags %}{% anchor_aliases %}")
    return template.render(Context({"page": page}))


def aliases_json(html):
    start = html.index(">", html.index('id="anchor-aliases"')) + 1
    return json.loads(html[start : html.index("</script>", start)])


class TestAnchorAliasesTag:
    def test_renders_nothing_without_a_page(self):
        assert render(None).strip() == ""

    def test_renders_nothing_for_a_page_without_aliases(self):
        assert render(make_page()).strip() == ""

    def test_renders_this_pages_aliases_and_the_script(self):
        page = make_page(anchors=("current-anchor", "other-current"))
        make_alias(page, old="old-one", new="current-anchor")
        make_alias(page, old="old-two", new="other-current")
        make_alias(make_page(slug="elsewhere"), old="not-this-page")

        html = render(page)

        assert aliases_json(html) == {
            "old-one": "current-anchor",
            "old-two": "other-current",
        }
        assert "js/anchor_aliases.js" in html

    def test_json_is_escaped_inside_the_script_tag(self):
        """Editor-entered text can't close the <script> tag early."""
        page = make_page()
        AnchorAlias.objects.create(
            page=page, old_anchor="</script><b>x", new_anchor="current-anchor"
        )
        html = render(page)
        assert "</script><b>" not in html
        assert aliases_json(html) == {"</script><b>x": "current-anchor"}


@override_settings(GITHUB_SHA="0123456789")
def test_published_page_includes_its_aliases():
    page = make_page()
    Site.objects.update_or_create(
        hostname="localhost",
        defaults={"root_page": Page.get_first_root_node(), "is_default_site": True},
    )
    make_alias(page)
    response = Client().get(page.url)
    assert response.status_code == 200
    assert aliases_json(response.content.decode()) == {"old-anchor": "current-anchor"}
