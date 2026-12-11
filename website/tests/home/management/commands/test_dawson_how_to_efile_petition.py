from unittest.mock import patch

import pytest
from wagtail.models import Locale, Page, Site

from home.management.commands.pages.rules_and_guidance.dawson_how_to_efile_petition import (
    DawsonHowToEfilePetitionPageInitializer,
)
from home.management.commands.update_pages import pages_to_update
from home.models.pages.petitioner_experience import PetitionerExperiencePage
from home.models.utils.execute_script import ExecuteScript


@pytest.mark.django_db
@pytest.mark.parametrize("existing_placeholder", [False, True])
def test_initializer_creates_or_updates_the_dawson_efile_guide(existing_placeholder):
    assert DawsonHowToEfilePetitionPageInitializer in pages_to_update

    Locale.objects.get_or_create(language_code="en")
    home_page = Page.objects.filter(slug="home").first()
    if home_page is None:
        home_page = Page.add_root(title="Home", slug="home")
    Site.objects.get_or_create(
        hostname="localhost",
        defaults={"root_page": home_page, "is_default_site": True},
    )
    user_guides_page = home_page.add_child(
        instance=Page(title="DAWSON User Guides", slug="dawson-user-guides")
    )

    if existing_placeholder:
        placeholder = home_page.add_child(
            instance=PetitionerExperiencePage(
                title="How to e-file a Petition",
                slug="dawson-how-to-e-file-a-petition",
                body=[],
            )
        )
        placeholder.save_revision().publish()
        legacy_script = ExecuteScript.create_script(
            "WAG-1450: How to e-file a Petition", execution_status="SUCCESS"
        )

    with patch.object(
        DawsonHowToEfilePetitionPageInitializer,
        "get_document_url",
        side_effect=lambda filename: f"/documents/{filename}",
    ):
        DawsonHowToEfilePetitionPageInitializer().run()

    page = PetitionerExperiencePage.objects.get(slug="dawson-how-to-e-file-a-petition")
    script = ExecuteScript.objects.get(
        command_name=DawsonHowToEfilePetitionPageInitializer.SCRIPT_NAME
    )
    timeline = page.body[0].value

    assert page.title == "How to e-file a Petition"
    assert page.show_floating_definitions_button is True
    assert (
        page.breadcrumb_title == "DAWSON User Guides & Electronic Filing Instructions"
    )
    assert page.breadcrumb_page_url == user_guides_page.url
    assert timeline["show_title"] is False
    introduction = timeline["introduction"].source
    assert introduction.count("<p>") == 2
    assert (
        "management system.</p><p>In most cases, the Court must receive" in introduction
    )
    assert timeline["show_numbers_in_bubbles"] is True
    assert timeline["warning_callout"]["heading"] == "Important Reminder"
    assert len(timeline["phases"]) == 5
    assert all(not phase.value["your_tasks"] for phase in timeline["phases"])
    assert all(
        phase.value["default_to_open"] == (idx == 0)
        for idx, phase in enumerate(timeline["phases"])
    )
    assert script.execution_status == "SUCCESS"
    assert page.live
    if existing_placeholder:
        assert page.pk == placeholder.pk
        legacy_script.refresh_from_db()
        assert legacy_script.execution_status == "SUCCESS"
        assert script.pk != legacy_script.pk

    with patch.object(
        DawsonHowToEfilePetitionPageInitializer,
        "get_document_url",
        side_effect=lambda filename: f"/documents/{filename}",
    ):
        DawsonHowToEfilePetitionPageInitializer().run()

    assert (
        PetitionerExperiencePage.objects.filter(
            slug="dawson-how-to-e-file-a-petition"
        ).count()
        == 1
    )
    assert ExecuteScript.objects.filter(command_name=script.command_name).count() == 1
