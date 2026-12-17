import json
import re
from unittest.mock import patch

import pytest
from django.core.exceptions import ValidationError
from django.test import RequestFactory
from wagtail.blocks import StructBlockValidationError
from wagtail.models import Locale, Page, Site

from home.models import FragmentRedirectPage
from home.models.pages.fragment_redirect import (
    FragmentRedirectBlock,
    validate_redirect_url,
)


def rows(*pairs):
    return [("redirect", {"fragment": f, "url": u}) for f, u in pairs]


@pytest.fixture
def update_github_sha_setting(settings):
    # The admin base template's build-info context processor requires this.
    settings.GITHUB_SHA = "0000000"


@pytest.fixture
def home(db):
    Locale.objects.get_or_create(language_code="en")
    root = Page.get_first_root_node() or Page.add_root(title="Root", slug="root")
    home = root.add_child(instance=Page(title="Home", slug="test-home"))
    Site.objects.all().delete()
    Site.objects.create(hostname="testserver", root_page=home, is_default_site=True)
    return home


@pytest.fixture
def redirect_page(home):
    return home.add_child(
        instance=FragmentRedirectPage(
            title="Old FAQs",
            slug="old-faqs",
            default_redirect_url="/new-guide",
            redirects=rows(("#FAQS6", "/help#FAQS24")),
        )
    )


@pytest.mark.parametrize("url", ["/help", "/help#FAQS24", "https://example.com/a"])
def test_accepts_site_paths_and_https_urls(url):
    validate_redirect_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "javascript:alert(1)",
        "//example.com",
        "/\\example.com",
        "http://example.com",
        "https://",
        "help",
        "/a b",
        "/\texample.com",
        "https://[bad",
    ],
)
def test_rejects_unsafe_or_malformed_urls(url):
    with pytest.raises(ValidationError):
        validate_redirect_url(url)


def test_block_rejects_empty_fragment_and_bad_url():
    block = FragmentRedirectBlock()
    with pytest.raises(StructBlockValidationError) as error:
        block.clean(block.to_python({"fragment": "#", "url": "javascript:x"}))
    assert set(error.value.block_errors) == {"fragment", "url"}


def test_rejects_duplicate_fragments_ignoring_case_and_hash(redirect_page):
    redirect_page.redirects = rows(("#FAQS6", "/a"), ("faqs6", "/b"))
    with pytest.raises(ValidationError) as error:
        redirect_page.clean()
    assert "redirects" in error.value.message_dict


@pytest.mark.parametrize("url", ["/old-faqs", "/old-faqs/#FAQS1"])
def test_rejects_redirecting_to_itself(redirect_page, url):
    redirect_page.default_redirect_url = url
    with pytest.raises(ValidationError) as error:
        redirect_page.clean()
    assert "default_redirect_url" in error.value.message_dict


def test_serves_redirect_data_and_no_script_links(
    client, redirect_page, update_github_sha_setting
):
    response = client.get("/old-faqs/")
    html = response.content.decode()

    assert response.status_code == 200
    data = re.search(r'id="redirect-data"[^>]*>(.*?)</script>', html, re.S).group(1)
    assert json.loads(data) == {
        "fallback": "/new-guide",
        "map": {"faqs6": "/help#FAQS24"},
    }
    assert "js/fragment-redirect" in html
    assert 'href="/new-guide"' in html
    assert "Continue to" in html
    assert "You are being redirected" not in html
    assert 'href="/help#FAQS24"' in html


def test_url_without_trailing_slash_gets_slash_added(
    client, redirect_page, update_github_sha_setting
):
    response = client.get("/old-faqs")
    assert response.status_code == 301
    assert response["Location"] == "/old-faqs/"


def test_preview_does_not_redirect(redirect_page):
    request = RequestFactory().get("/")
    response = redirect_page.make_preview_request(request)
    assert "js/fragment-redirect" not in response.content.decode()


def test_excluded_from_sitemap(redirect_page):
    assert redirect_page.get_sitemap_urls() == []


def test_excluded_from_site_search(
    client, home, redirect_page, update_github_sha_setting
):
    other = home.add_child(instance=Page(title="Old FAQs archive", slug="archive"))

    with patch("search.views.Page.objects.live") as live:
        live.return_value.search.return_value = [redirect_page.page_ptr, other]
        response = client.get("/search/", {"query": "FAQs"})

    assert [r.pk for r in response.context["search_results"]] == [other.pk]
