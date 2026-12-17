import pytest
from wagtail.models import Locale, Page

from home.management.commands.pages.rules_and_guidance import (
    SideCardSortOrderUpdater,
    rules_and_guidance_pages_to_initialize,
)
from home.management.commands.update_pages import pages_to_update
from home.models import SideCard
from home.models.pages.petitioner_experience import PetitionerExperiencePage
from home.models.utils.execute_script import ExecuteScript

pytestmark = pytest.mark.django_db


@pytest.fixture
def page():
    Locale.objects.get_or_create(language_code="en")
    root = Page.add_root(title="Home", slug="home")
    page = root.add_child(
        instance=PetitionerExperiencePage(title="Guide", slug="guide")
    )
    page.save_revision().publish()
    return page


def add_card(page, title, sort_order=None):
    return SideCard.objects.create(
        page=page,
        header_title=title,
        color="blue",
        link_display_style="contact",
        links=[],
        sort_order=sort_order,
    )


def titles(page):
    return [card.header_title for card in page.side_cards.all()]


def test_registered_only_in_update_pages():
    assert SideCardSortOrderUpdater in pages_to_update
    assert SideCardSortOrderUpdater not in rules_and_guidance_pages_to_initialize


def test_sets_the_order_on_cards_that_have_none(page):
    # Created out of order and without a sort_order, like cards already on QA.
    add_card(page, "Need Legal Help?")
    add_card(page, "Helpful Links")
    add_card(page, "Clerk's Office")

    SideCardSortOrderUpdater().run()

    assert titles(page) == ["Helpful Links", "Clerk's Office", "Need Legal Help?"]
    script = ExecuteScript.objects.get(
        command_name=SideCardSortOrderUpdater.COMMAND_NAME
    )
    assert script.execution_status == "SUCCESS"


def test_republishes_so_the_latest_revision_has_the_order(page):
    add_card(page, "Need Legal Help?")
    add_card(page, "Clerk's Office")

    SideCardSortOrderUpdater().run()

    revision = PetitionerExperiencePage.objects.get(pk=page.pk).get_latest_revision()
    saved = {
        card["header_title"]: card["sort_order"]
        for card in revision.content["side_cards"]
    }
    assert saved == {"Clerk's Office": 1, "Need Legal Help?": 2}


def test_leaves_explicit_orders_and_other_cards_alone(page):
    add_card(page, "Need Legal Help?", sort_order=0)
    add_card(page, "Clerk's Office")
    other = add_card(page, "Something Else")

    SideCardSortOrderUpdater().run()

    orders = {c.header_title: c.sort_order for c in page.side_cards.all()}
    assert orders["Need Legal Help?"] == 0
    assert orders["Clerk's Office"] == 1
    other.refresh_from_db()
    assert other.sort_order is None


def test_skips_without_recording_when_a_page_has_unpublished_changes(page):
    add_card(page, "Clerk's Office")
    page.save_revision()  # a draft nobody has published

    SideCardSortOrderUpdater().run()

    assert not ExecuteScript.objects.filter(
        command_name=SideCardSortOrderUpdater.COMMAND_NAME
    ).exists()
    assert page.side_cards.get().sort_order is None


def test_records_success_when_there_is_nothing_to_do(page):
    SideCardSortOrderUpdater().run()

    script = ExecuteScript.objects.get(
        command_name=SideCardSortOrderUpdater.COMMAND_NAME
    )
    assert script.execution_status == "SUCCESS"
    assert "No side cards needed" in script.execution_log


def test_runs_only_once(page):
    add_card(page, "Clerk's Office")
    SideCardSortOrderUpdater().run()
    later = add_card(page, "Need Legal Help?")

    SideCardSortOrderUpdater().run()

    later.refresh_from_db()
    assert later.sort_order is None
    assert (
        ExecuteScript.objects.filter(
            command_name=SideCardSortOrderUpdater.COMMAND_NAME
        ).count()
        == 1
    )
