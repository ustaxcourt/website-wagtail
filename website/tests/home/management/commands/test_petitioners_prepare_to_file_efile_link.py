import pytest
from wagtail.models import Locale, Page, Site

from home.management.commands.pages.rules_and_guidance import (
    PetitionersPrepareToFileEfileLinkUpdater,
)
from home.management.commands.update_pages import pages_to_update
from home.models.pages.petitioner_experience import PetitionerExperiencePage
from home.models.utils.execute_script import ExecuteScript

COMMAND = PetitionersPrepareToFileEfileLinkUpdater.COMMAND_NAME
OLD = '<p><a href="/efile-a-petition">Here are the instructions</a></p>'


@pytest.fixture
def prepare_page(db):
    Locale.objects.get_or_create(language_code="en")
    root = Page.objects.filter(depth=1).first() or Page.add_root(
        title="Root", slug="root"
    )
    home = root.add_child(instance=Page(title="Home", slug="home"))
    Site.objects.get_or_create(
        hostname="localhost", defaults={"root_page": home, "is_default_site": True}
    )
    page = home.add_child(
        instance=PetitionerExperiencePage(
            title="Prepare to File",
            slug="petitioners-prepare-to-file",
            body=[{"type": "paragraph", "value": OLD}],
        )
    )
    page.save_revision().publish()
    return page


def _body(page):
    return str(PetitionerExperiencePage.objects.get(pk=page.pk).body.get_prep_value())


def test_registered_in_update_pages():
    assert PetitionersPrepareToFileEfileLinkUpdater in pages_to_update


def test_replaces_the_old_link_and_publishes(prepare_page):
    PetitionersPrepareToFileEfileLinkUpdater().run()

    assert "/dawson-how-to-e-file-a-petition" in _body(prepare_page)
    assert "/efile-a-petition" not in _body(prepare_page)
    revision = PetitionerExperiencePage.objects.get(pk=prepare_page.pk).latest_revision
    assert "/dawson-how-to-e-file-a-petition" in str(revision.content["body"])
    assert ExecuteScript.objects.get(command_name=COMMAND).execution_status == "SUCCESS"


def test_runs_only_once(prepare_page):
    PetitionersPrepareToFileEfileLinkUpdater().run()
    assert PetitionersPrepareToFileEfileLinkUpdater().run() == 0
    assert ExecuteScript.objects.filter(command_name=COMMAND).count() == 1


def test_defers_without_recording_when_page_has_a_draft(prepare_page):
    prepare_page.title = "Editor draft"
    prepare_page.save_revision()

    PetitionersPrepareToFileEfileLinkUpdater().run()

    assert "/efile-a-petition" in _body(prepare_page)
    assert not ExecuteScript.objects.filter(command_name=COMMAND).exists()


def test_waits_without_recording_when_page_is_missing(db):
    PetitionersPrepareToFileEfileLinkUpdater().run()
    assert not ExecuteScript.objects.filter(command_name=COMMAND).exists()
