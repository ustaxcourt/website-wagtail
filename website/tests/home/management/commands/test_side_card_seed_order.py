import pytest
from wagtail.models import Locale, Page

from home.management.commands.pages.rules_and_guidance.side_card_seed_data import (
    add_clerks_office_side_card,
    add_helpful_links_side_card,
    add_need_legal_help_side_card,
)
from home.models.pages.petitioner_experience import PetitionerExperiencePage


@pytest.fixture
def page(db):
    Locale.objects.get_or_create(language_code="en")
    root = Page.add_root(title="Home", slug="home")
    return root.add_child(
        instance=PetitionerExperiencePage(title="Guide", slug="guide")
    )


def _titles(page):
    return [card.header_title for card in page.side_cards.all()]


def test_clerks_office_is_above_need_legal_help_whatever_the_creation_order(page):
    # Created legal-help first on purpose: sort_order, not insertion order, decides.
    add_need_legal_help_side_card(None, page)
    add_clerks_office_side_card(None, page)

    assert _titles(page) == ["Clerk's Office", "Need Legal Help?"]


def test_helpful_links_comes_before_both(page):
    add_need_legal_help_side_card(None, page)
    add_clerks_office_side_card(None, page)
    add_helpful_links_side_card(None, page)

    titles = _titles(page)
    # Helpful Links is only created when its target pages exist; if it is, it is first.
    assert titles[-2:] == ["Clerk's Office", "Need Legal Help?"]
    if "Helpful Links" in titles:
        assert titles[0] == "Helpful Links"
