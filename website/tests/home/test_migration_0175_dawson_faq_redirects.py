import importlib

import pytest
from django.apps import apps
from wagtail.models import Locale, Page, Site

from home.models import FragmentRedirect

migration = importlib.import_module(
    "home.migrations.0175_data_create_dawson_faq_fragment_redirects"
)

pytestmark = pytest.mark.django_db

TARGET_SLUGS = [
    "dawson",
    "release-notes",
    "court-fees",
    "dawson-how-to-update-contact-info",
    "petitioners-help",
    "dawson-how-to-pay-filing-fee",
    "dawson-troubleshoot-file-uploads",
    "dawson-user-guides",
]


@pytest.fixture
def home():
    Locale.objects.get_or_create(language_code="en")
    root = Page.get_first_root_node() or Page.add_root(title="Root", slug="root")
    home = Page(title="Home", slug="home")
    root.add_child(instance=home)
    Site.objects.create(hostname="localhost", root_page=home, is_default_site=True)
    return home


@pytest.fixture
def target_pages(home):
    pages = {}
    for slug in TARGET_SLUGS:
        page = Page(title=slug, slug=slug)
        home.add_child(instance=page)
        pages[slug] = page
    return pages


def run():
    migration.create_redirects(apps, None)


def rules_of(old_path):
    redirect = FragmentRedirect.objects.get(old_path=old_path)
    return {r.fragment: r for r in redirect.rules.all()}


def test_creates_one_redirect_per_old_faq_page(target_pages):
    run()
    assert set(FragmentRedirect.objects.values_list("old_path", flat=True)) == {
        "/dawson-faqs-basics",
        "/dawson-faqs-account-management",
        "/dawson-faqs-case-management",
        "/dawson-faqs-training-and-support",
        "/dawson-faqs-searches-public-access",
    }
    for redirect in FragmentRedirect.objects.all():
        assert redirect.fallback_page_id == target_pages["dawson"].id
        assert redirect.note == migration.NOTE


def test_rules_target_pages_anchors_and_external_urls(target_pages):
    run()
    basics = rules_of("/dawson-faqs-basics")
    assert basics["FAQS2"].target_page_id == target_pages["release-notes"].id
    assert basics["FAQS5"].external_url == "https://status.ustaxcourt.gov"
    assert basics["FAQS5"].target_page_id is None

    case = rules_of("/dawson-faqs-case-management")
    assert case["FAQS1"].target_page_id == target_pages["petitioners-help"].id
    assert case["FAQS1"].target_anchor == "FAQ2"

    searches = rules_of("/dawson-faqs-searches-public-access")
    assert (
        searches["START3"].external_url == "https://dawson.ustaxcourt.gov/todays-orders"
    )


def test_no_redirect_and_file_faqs_get_no_rule(target_pages):
    run()
    assert set(rules_of("/dawson-faqs-account-management")) == {
        "FAQS1", "FAQS2", "FAQS3", "FAQS6", "FAQS7"
    }  # fmt: skip
    assert set(rules_of("/dawson-faqs-case-management")) == {
        "FAQS1", "FAQS2", "FAQS6", "FAQS7"
    }  # fmt: skip
    assert "START4" not in rules_of("/dawson-faqs-searches-public-access")


def test_does_nothing_without_the_fallback_page(home):
    run()
    assert not FragmentRedirect.objects.exists()


def test_missing_target_page_is_left_to_the_fallback(target_pages):
    target_pages["court-fees"].delete()
    run()
    assert "FAQS3" not in rules_of("/dawson-faqs-basics")
    assert "FAQS1" in rules_of("/dawson-faqs-basics")


def test_does_not_overwrite_an_existing_redirect(target_pages):
    FragmentRedirect.objects.create(
        old_path="/dawson-faqs-basics",
        fallback_page=target_pages["court-fees"],
        note="edited by an editor",
    )
    run()
    existing = FragmentRedirect.objects.get(old_path="/dawson-faqs-basics")
    assert existing.note == "edited by an editor"
    assert existing.fallback_page_id == target_pages["court-fees"].id
    assert not existing.rules.exists()
    assert FragmentRedirect.objects.count() == 5


def test_rerunning_is_a_no_op(target_pages):
    run()
    before = sorted(FragmentRedirect.objects.values_list("old_path", "rules__fragment"))
    run()
    assert (
        sorted(FragmentRedirect.objects.values_list("old_path", "rules__fragment"))
        == before
    )


def test_reverse_deletes_only_untouched_redirects(target_pages):
    run()
    edited = FragmentRedirect.objects.get(old_path="/dawson-faqs-basics")
    edited.note = "edited by an editor"
    edited.save()
    migration.delete_redirects(apps, None)
    assert list(FragmentRedirect.objects.values_list("old_path", flat=True)) == [
        "/dawson-faqs-basics"
    ]
