import pytest
from taggit.models import Tag
from wagtail.contrib.redirects.models import Redirect
from wagtail.models import Collection, Locale, Page, Site

from home.data.role_tag_names import ROLE_TAGS_NAMES
from home.data.tag_and_collection_names import TAGS_AND_COLLECTION_NAMES
from home.management.commands.pages.efiling_and_case_maintenance import (
    dawson_faqs_content as content,
)
from home.management.commands.pages.efiling_and_case_maintenance.dawson_faqs_consolidation import (
    OLD_SLUGS,
    DawsonFaqsConsolidation,
)
from home.management.commands.pages.efiling_and_case_maintenance.dawson_faqs_page import (
    DawsonFaqsPageInitializer,
)
from home.management.commands.update_pages import pages_to_update
from home.models import (
    EnhancedStandardPage,
    NavigationMenu,
    PetitionerExperiencePage,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def home():
    Locale.objects.get_or_create(language_code="en")
    root = Page.get_first_root_node() or Page.add_root(title="Root", slug="root")
    if not Collection.get_first_root_node():
        Collection.add_root(name="Root")
    for name in TAGS_AND_COLLECTION_NAMES + ROLE_TAGS_NAMES:
        Tag.objects.get_or_create(
            slug=name.lower().replace(" ", "-"), defaults={"name": name}
        )
    home = Page(title="Home", slug="home")
    root.add_child(instance=home)
    Site.objects.create(hostname="localhost", root_page=home, is_default_site=True)
    return home


def add_page(home, slug):
    page = home.add_child(instance=EnhancedStandardPage(title=slug, slug=slug))
    page.save_revision().publish()
    return page


@pytest.fixture
def old_site(home):
    """The five old pages, the other redirect targets and a menu linking to one."""
    old_pages = [add_page(home, slug) for slug in OLD_SLUGS]
    for slug in [
        "release-notes",
        "dawson-how-to-update-contact-info",
        "dawson-user-guides",
    ]:
        add_page(home, slug)
    NavigationMenu.objects.all().delete()
    NavigationMenu.objects.create(
        menu_items=[
            (
                "section",
                {
                    "title": "RESOURCES",
                    "sub_links": [{"title": "DAWSON FAQ's", "page": old_pages[-1]}],
                },
            )
        ]
    )
    return home


def test_page_has_23_questions_under_8_filters_in_mockup_order(home):
    DawsonFaqsPageInitializer().run()

    page = PetitionerExperiencePage.objects.get(slug="dawson-faqs")
    value = page.body[0].value
    questions = value["questions"]
    assert [qa["anchortag"] for qa in questions] == [
        question[1] for question in content.QUESTIONS
    ]
    assert len(questions) == 23
    # The buttons follow the mockup, not the order tags first appear on questions.
    assert [slug for slug, _ in value.filter_tags] == [
        slug for slug, _ in content.FILTER_TAGS
    ]
    assert questions[0]["anchortag"] == "what-is-dawson"
    # The cost question was added after the mockup, so it comes last.
    assert questions[-1]["anchortag"] == "cost"
    contact = {
        qa["filtertag"] for qa in questions if "contact information" in qa["question"]
    }
    assert contact == {"account-management", "admissions-practitioner-accounts"}
    assert page.side_cards.count() == 2


def test_page_renders_resource_cards_without_expand_all(home, client, settings):
    settings.GITHUB_SHA = "0000000"
    DawsonFaqsPageInitializer().run()

    html = client.get("/dawson-faqs/").content.decode()

    assert "data-faq-expand-all" not in html
    assert html.count('class="quick-access-tile-link ') == 5


def test_retires_the_old_pages(old_site):
    DawsonFaqsPageInitializer().run()

    DawsonFaqsConsolidation().run()

    assert not Page.objects.filter(slug__in=OLD_SLUGS, live=True).exists()
    redirects = Redirect.objects.filter(redirect_page__slug="dawson-faqs")
    assert {r.old_path for r in redirects} == {f"/{slug}" for slug in OLD_SLUGS}
    link = NavigationMenu.objects.get().menu_items[0].value["sub_links"][0]
    assert link["page"].slug == "dawson-faqs"


def test_keeps_old_pages_without_the_new_one(old_site):
    DawsonFaqsConsolidation().run()

    assert Page.objects.filter(slug__in=OLD_SLUGS, live=True).count() == len(OLD_SLUGS)


def test_page_is_created_before_old_pages_are_retired():
    assert pages_to_update.index(DawsonFaqsPageInitializer) < pages_to_update.index(
        DawsonFaqsConsolidation
    )
