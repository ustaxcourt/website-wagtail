import logging

import pytest
from wagtail.models import Locale, Page, Site

from home.management.commands.pages.rules_and_guidance import (
    DawsonFaqFragmentRedirectsSeeder,
    rules_and_guidance_pages_to_initialize,
)
from home.management.commands.pages.rules_and_guidance.dawson_faq_fragment_redirects import (
    DAWSON_FAQ_REDIRECTS,
)
from home.management.commands.update_pages import pages_to_update
from home.models import EnhancedStandardPage, FragmentRedirect
from home.models.utils.execute_script import ExecuteScript

pytestmark = pytest.mark.django_db

COMMAND_NAME = DawsonFaqFragmentRedirectsSeeder.COMMAND_NAME
OLD_PATHS = [old_path for old_path, _, _ in DAWSON_FAQ_REDIRECTS]
INTERNAL_TARGETS = {
    target
    for _, fallback, rules in DAWSON_FAQ_REDIRECTS
    for target in [fallback] + [rule[1] for rule in rules]
    if not target.startswith("http")
}


@pytest.fixture
def home():
    Locale.objects.get_or_create(language_code="en")
    root = Page.get_first_root_node() or Page.add_root(title="Root", slug="root")
    home = Page(title="Home", slug="home")
    root.add_child(instance=home)
    Site.objects.create(hostname="localhost", root_page=home, is_default_site=True)
    return home


def add_pages(home, paths):
    for path in paths:
        page = home.add_child(
            instance=EnhancedStandardPage(title=path, slug=path.strip("/"))
        )
        page.save_revision().publish()


@pytest.fixture
def site(home):
    add_pages(home, INTERNAL_TARGETS)
    return home


def redirect(old_path):
    return FragmentRedirect.objects.get(old_path=old_path)


def rule_targets(old_path):
    return {
        rule.fragment: rule.external_url or rule.target_url()
        for rule in redirect(old_path).rules.all()
    }


def test_registered_only_in_update_pages():
    assert DawsonFaqFragmentRedirectsSeeder in pages_to_update
    assert (
        DawsonFaqFragmentRedirectsSeeder not in rules_and_guidance_pages_to_initialize
    )


def test_creates_a_redirect_for_each_old_faq_page(site):
    DawsonFaqFragmentRedirectsSeeder().run()

    assert sorted(
        FragmentRedirect.objects.values_list("old_path", flat=True)
    ) == sorted(OLD_PATHS)
    script = ExecuteScript.objects.get(command_name=COMMAND_NAME)
    assert script.execution_status == "SUCCESS"


def test_fallbacks_follow_the_ticket(site):
    DawsonFaqFragmentRedirectsSeeder().run()

    fallbacks = {
        r.old_path: r.fallback_page.url_path.rstrip("/").split("/")[-1]
        for r in FragmentRedirect.objects.all()
    }
    assert fallbacks == {
        "/dawson-faqs-basics": "dawson",
        "/dawson-faqs-account-management": "dawson",
        "/dawson-faqs-case-management": "dawson",
        "/dawson-faqs-training-and-support": "dawson-user-guides",
        "/dawson-faqs-searches-public-access": "dawson-user-guides",
    }


def test_questions_marked_no_redirect_get_no_rule(site):
    DawsonFaqFragmentRedirectsSeeder().run()

    assert "FAQS4" not in rule_targets("/dawson-faqs-account-management")
    assert "FAQS3" not in rule_targets("/dawson-faqs-case-management")
    assert "START4" not in rule_targets("/dawson-faqs-searches-public-access")


def test_external_targets_and_anchors(site):
    DawsonFaqFragmentRedirectsSeeder().run()

    assert (
        rule_targets("/dawson-faqs-basics")["FAQS5"] == "https://status.ustaxcourt.gov"
    )
    rule = redirect("/dawson-faqs-training-and-support").rules.get(fragment="FAQS2")
    assert rule.target_anchor == "FAQ14"
    assert rule.target_page.slug == "petitioners-help"


def test_a_missing_target_page_is_logged_and_left_out(home, caplog):
    add_pages(home, INTERNAL_TARGETS - {"/court-fees"})

    with caplog.at_level(logging.WARNING):
        DawsonFaqFragmentRedirectsSeeder().run()

    assert "FAQS3" not in rule_targets("/dawson-faqs-basics")
    assert "FAQS2" in rule_targets("/dawson-faqs-basics")
    assert "/dawson-faqs-basics#FAQS3" in caplog.text
    script = ExecuteScript.objects.get(command_name=COMMAND_NAME)
    assert script.execution_status == "SUCCESS"
    assert "/court-fees" in script.execution_log


def test_missing_fallback_pages_skip_without_recording(home, caplog):
    add_pages(home, INTERNAL_TARGETS - {"/dawson-user-guides"})

    with caplog.at_level(logging.WARNING):
        assert DawsonFaqFragmentRedirectsSeeder().run() == 0

    assert not FragmentRedirect.objects.exists()
    assert not ExecuteScript.objects.filter(command_name=COMMAND_NAME).exists()
    assert "dawson-user-guides" in caplog.text


def test_does_not_change_an_existing_redirect(site):
    existing = FragmentRedirect.objects.create(
        old_path="/dawson-faqs-basics", note="edited by an editor"
    )

    DawsonFaqFragmentRedirectsSeeder().run()

    existing.refresh_from_db()
    assert existing.note == "edited by an editor"
    assert existing.rules.count() == 0
    assert FragmentRedirect.objects.count() == len(OLD_PATHS)


def test_an_existing_redirect_with_different_casing_is_not_duplicated(site):
    existing = FragmentRedirect.objects.create(old_path="/DAWSON-FAQS-BASICS")

    DawsonFaqFragmentRedirectsSeeder().run()

    assert (
        FragmentRedirect.objects.filter(old_path__iexact="/dawson-faqs-basics").count()
        == 1
    )
    existing.refresh_from_db()
    assert existing.rules.count() == 0


def test_runs_only_once(site):
    DawsonFaqFragmentRedirectsSeeder().run()
    FragmentRedirect.objects.all().delete()

    DawsonFaqFragmentRedirectsSeeder().run()

    assert not FragmentRedirect.objects.exists()
    assert ExecuteScript.objects.filter(command_name=COMMAND_NAME).count() == 1


def test_a_failure_is_recorded_and_raised(site, monkeypatch):
    def boom(self):
        raise RuntimeError("boom")

    monkeypatch.setattr(DawsonFaqFragmentRedirectsSeeder, "seed", boom)

    with pytest.raises(RuntimeError):
        DawsonFaqFragmentRedirectsSeeder().run()

    script = ExecuteScript.objects.get(command_name=COMMAND_NAME)
    assert script.execution_status == "FAILURE"
