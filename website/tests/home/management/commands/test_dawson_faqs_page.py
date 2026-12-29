import pytest
from taggit.models import Tag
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
from home.management.commands.pages.rules_and_guidance.dawson_faq_fragment_redirects import (
    DAWSON_FAQ_REDIRECTS,
    PREVIOUS_NOTE,
)
from home.management.commands.update_pages import pages_to_update
from home.models import (
    EnhancedStandardPage,
    FragmentRedirect,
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


def test_page_has_every_question_under_the_mockup_filters(home):
    DawsonFaqsPageInitializer().run()

    page = PetitionerExperiencePage.objects.get(slug="dawson-faqs")
    value = page.body[0].value
    assert [qa["anchortag"] for qa in value["questions"]] == [
        question[1] for question in content.QUESTIONS
    ]
    assert value.filter_tags == content.FILTER_TAGS
    assert page.side_cards.count() == 7


def test_page_renders_cards_and_expand_all(home, client, settings):
    settings.GITHUB_SHA = "0000000"
    DawsonFaqsPageInitializer().run()

    html = client.get("/dawson-faqs/").content.decode()

    assert "data-faq-expand-all" in html
    assert html.count("side-card__card-link") == 5


def test_every_redirect_anchor_is_a_question():
    anchors = {question[1] for question in content.QUESTIONS}
    used = {
        anchor
        for _, _, rules in DAWSON_FAQ_REDIRECTS
        for _, _, anchor in rules
        if anchor
    }
    assert used <= anchors


def test_retires_the_old_pages(old_site):
    FragmentRedirect.objects.create(old_path="/dawson-faqs-basics", note=PREVIOUS_NOTE)
    DawsonFaqsPageInitializer().run()

    DawsonFaqsConsolidation().run()

    assert not Page.objects.filter(slug__in=OLD_SLUGS, live=True).exists()
    assert FragmentRedirect.objects.count() == len(OLD_SLUGS)
    assert not FragmentRedirect.objects.filter(note=PREVIOUS_NOTE).exists()
    link = NavigationMenu.objects.get().menu_items[0].value["sub_links"][0]
    assert link["page"].slug == "dawson-faqs"


def test_keeps_old_pages_without_the_new_one(old_site):
    DawsonFaqsConsolidation().run()

    assert Page.objects.filter(slug__in=OLD_SLUGS, live=True).count() == len(OLD_SLUGS)


def test_page_is_created_before_old_pages_are_retired():
    assert pages_to_update.index(DawsonFaqsPageInitializer) < pages_to_update.index(
        DawsonFaqsConsolidation
    )
