import re
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from taggit.models import Tag
from home.models import (
    NavigationRibbon,
    NavigationRibbonLink,
    RelatedPage,
    SimpleCard,
    SimpleCardGroup,
    DawsonPage,
)
from django.test import TestCase, RequestFactory
from wagtail.models import Locale, Page, Site, Collection
from home.models.utils.execute_script import ExecuteScript
from home.management.commands.pages.efiling_and_case_maintenance.definitions_page import (
    DefinitionsPageInitializer,
)
from home.management.commands.pages.rules_and_guidance.guidence_for_petitioners import (
    GuidenceForPetitionersPageInitializer,
)


class TestDefinitionsPageInitializer(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

        Locale.objects.get_or_create(language_code="en")

        root_page = Page.objects.filter(depth=1).first()
        if root_page is None:
            root_page = Page.add_root(title="Root", slug="root")

        home_page = Page(title="Home", slug="home")
        root_page.add_child(instance=home_page)

        Site.objects.get_or_create(
            hostname="localhost",
            defaults={"root_page": home_page, "is_default_site": True},
        )

        Collection.add_root(name="Root")
        NavigationRibbon.objects.create(name="Guidance for Petitioners Ribbon")
        dawson_page = DawsonPage(
            title="DAWSON",
            slug="dawson",
            search_description="Dawson eFiling main page",
            body="Placeholder body text.",
        )
        home_page.add_child(instance=dawson_page)
        dawson_card_group = SimpleCardGroup(
            group_label="Filing a Petition", parent_page=dawson_page
        )
        dawson_card_group.save()
        reference_materials_card = SimpleCard(
            card_title="Reference Materials",
            card_icon="book",
            parent_page=dawson_card_group,
        )
        reference_materials_card.save()
        glossary_page = Page(slug="petitioners-glossary", title="Petitioners Glossary")
        home_page.add_child(instance=glossary_page)

        TAGS_AND_COLLECTION_NAMES = [
            "Administrative Orders",
            "Cases Commenced in the Court of Appeals",
            "Citation and Style Manual",
            "Clinics",
            "DAWSON Training Guides",
            "Directory",
            "Discipline",
            "Engagement & Outreach",
            "Events and Webinars",
            "Fees & Charges",
            "Forms",
            "Guidance for Petitioners",
            "Guidance for Practitioners",
            "History",
            "Internship Programs",
            "Judges & Bios",
            "Judicial Conduct and Disability Procedures",
            "Law Clerk Programs",
            "LITC",
            "Mission Statement",
            "Pamphlets",
            "Press Releases",
            "Pro Bono Programs",
            "Records (Transcripts & Copies)",
            "DAWSON Release Notes",
            "Remote Proceedings",
            "Reports & Statistics",
            "Rules Comments and Suggestions",
            "Tax Court Reports",
            "Tax Court Rules",
            "Trial Sessions",
            "Vacancy Announcements",
        ]

        ROLE_TAGS_NAMES = [
            "Role Content Manager",
            "Role Website Manager",
            "Role Chief Judge",
            "Role Dawson Contributor",
            "Role Public Affairs",
            "Role Clerk Office",
            "Role Hr Committee",
            "Role Pro Se Committee",
            "Role Rules Committee",
            "Role Admissions Committee",
            "Role Ethics Committee",
            "Role Disciplinary Committee",
            "Role Reporters Office",
            "Role Appellate Reports",
            "Role Case Services",
        ]

        for tag_name in TAGS_AND_COLLECTION_NAMES:
            slug = re.sub(r"\s+", "-", tag_name.lower())
            # Use the slug to check for existence, and provide the name as a default
            # for creation. This avoids the unique constraint error.
            Tag.objects.get_or_create(slug=slug, defaults={"name": tag_name})

        for tag_name in ROLE_TAGS_NAMES:
            slug = re.sub(r"\s+", "-", tag_name.lower())
            # Use the slug to check for existence, and provide the name as a default
            # for creation. This avoids the unique constraint error.
            Tag.objects.get_or_create(slug=slug, defaults={"name": tag_name})

    def test_definitions_page_creates(self):
        initializer = DefinitionsPageInitializer()
        initializer.create()

        assert Page.objects.filter(slug="definitions").exists()

    def test_definitions_page_runs(self):
        initializer = DefinitionsPageInitializer()
        initializer.run()

        assert Page.objects.filter(slug="definitions").exists()

    def test_definitions_page_runs_with_petitioners_page_existing(self):
        petitioners_page_initializer = GuidenceForPetitionersPageInitializer()
        petitioners_page_initializer.create()

        initializer = DefinitionsPageInitializer()
        initializer.run()

        assert Page.objects.filter(slug="definitions").exists()

    def test_create_returns_when_home_page_is_missing(self):
        initializer = DefinitionsPageInitializer()
        with patch.object(Page.objects, "get", side_effect=Page.DoesNotExist):
            initializer.create()

    def test_create_page_info_returns_when_definitions_page_exists(self):
        initializer = DefinitionsPageInitializer()
        with (
            patch.object(Page.objects, "filter") as filter_pages,
        ):
            filter_pages.return_value.exists.return_value = True
            initializer.create_page_info(Page())

    def test_petitioners_ribbon_update_outcomes(self):
        initializer = DefinitionsPageInitializer()
        with patch.object(NavigationRibbon.objects, "filter") as filter_ribbons:
            filter_ribbons.return_value.first.return_value = None
            assert initializer._update_petitioners_ribbon() == (
                False,
                "Guidance for Petitioners Ribbon not found",
            )

        ribbon = MagicMock()
        with (
            patch.object(NavigationRibbon.objects, "filter") as filter_ribbons,
            patch.object(NavigationRibbonLink.objects, "filter") as filter_links,
        ):
            filter_ribbons.return_value.first.return_value = ribbon
            filter_links.return_value.delete.return_value = (0, {})
            assert initializer._update_petitioners_ribbon() == (
                True,
                "No glossary links found in ribbon (already clean)",
            )

            filter_links.return_value.delete.return_value = (2, {})
            assert initializer._update_petitioners_ribbon() == (
                True,
                "Removed 2 glossary link(s) from Guidance for Petitioners Ribbon",
            )
            ribbon.save_revision.assert_called_once()

        with patch.object(
            NavigationRibbon.objects, "filter", side_effect=RuntimeError("database")
        ):
            assert initializer._update_petitioners_ribbon() == (
                False,
                "Error: database",
            )

    def test_reference_materials_card_update_outcomes(self):
        initializer = DefinitionsPageInitializer()
        with patch.object(SimpleCard.objects, "filter") as filter_cards:
            filter_cards.return_value.first.return_value = None
            assert initializer._update_reference_materials_card() == (
                False,
                "Reference Materials card not found",
            )

        card = SimpleCard()
        with (
            patch.object(SimpleCard.objects, "filter") as filter_cards,
            patch.object(RelatedPage.objects, "filter") as filter_related_pages,
        ):
            filter_cards.return_value.first.return_value = card
            filter_related_pages.return_value.first.return_value = None
            assert initializer._update_reference_materials_card() == (
                False,
                "Definitions link not found in Reference Materials card",
            )

            related_page = MagicMock(url="/petitioners-glossary")
            filter_related_pages.return_value.first.return_value = related_page
            assert initializer._update_reference_materials_card() == (
                True,
                "Updated Definitions URL in Reference Materials card",
            )
            related_page.save.assert_called_once()
            self.assertEqual(related_page.url, "/definitions")

            related_page.url = "/definitions"
            assert initializer._update_reference_materials_card() == (
                True,
                "Definitions URL already correct in Reference Materials card",
            )

        with patch.object(
            SimpleCard.objects, "filter", side_effect=RuntimeError("database")
        ):
            assert initializer._update_reference_materials_card() == (
                False,
                "Error: database",
            )

    def test_delete_petitioners_glossary_page_outcomes(self):
        initializer = DefinitionsPageInitializer()
        with patch.object(Page.objects, "filter") as filter_pages:
            filter_pages.return_value.first.return_value = None
            assert initializer._delete_petitioners_glossary_page() == (
                True,
                "No petitioners-glossary page found (already deleted)",
            )

            glossary_page = MagicMock(title="Petitioners Glossary")
            filter_pages.return_value.first.return_value = glossary_page
            assert initializer._delete_petitioners_glossary_page() == (
                True,
                "Deleted petitioners-glossary page: Petitioners Glossary",
            )
            glossary_page.delete.assert_called_once()

        with patch.object(Page.objects, "filter", side_effect=RuntimeError("database")):
            assert initializer._delete_petitioners_glossary_page() == (
                False,
                "Error: database",
            )

    def test_recreate_definitions_page_outcomes(self):
        initializer = DefinitionsPageInitializer()
        initializer.create = MagicMock()
        with patch.object(Page.objects, "filter") as filter_pages:
            filter_pages.return_value.first.return_value = None
            assert initializer._recreate_definitions_page() == (
                True,
                "Deleted old definitions page and recreated it",
            )
            initializer.create.assert_called_once()

            initializer.create.reset_mock()
            definitions_page = MagicMock(title="Tax Court Definitions")
            filter_pages.return_value.first.return_value = definitions_page
            assert initializer._recreate_definitions_page() == (
                True,
                "Deleted old definitions page and recreated it",
            )
            definitions_page.delete.assert_called_once()
            initializer.create.assert_called_once()

        with patch.object(Page.objects, "filter", side_effect=RuntimeError("database")):
            assert initializer._recreate_definitions_page() == (
                False,
                "Error: database",
            )

    def _run_petitioners_page_update(self, body):
        class FakeEnhancedStandardPage:
            def __init__(self, blocks):
                self.body = blocks
                self.save_revision = MagicMock()
                self.save_revision.return_value.publish = MagicMock()

        page = FakeEnhancedStandardPage(body)
        page.specific = page
        query = SimpleNamespace(first=lambda: page)
        with (
            patch.object(Page.objects, "filter", return_value=query),
            patch(
                "home.management.commands.pages.efiling_and_case_maintenance."
                "definitions_page.EnhancedStandardPage",
                FakeEnhancedStandardPage,
            ),
        ):
            result = DefinitionsPageInitializer()._update_petitioners_page()
        return result, page

    def test_petitioners_page_update_rewrites_content_and_preserves_other_blocks(self):
        first_links = {
            "links": [
                {"title": "Glossary", "url": "/petitioners-glossary"},
                {"title": "Other", "url": "/other"},
            ]
        }
        short_second_links = {"links": [{"title": "Other", "url": "/other"}]}
        third_links = {"links": [{"title": "Other", "url": "/other"}]}
        body = [
            SimpleNamespace(
                block_type="paragraph", value="Glossary is here. Keep this"
            ),
            SimpleNamespace(block_type="paragraph", value="A paragraph."),
            SimpleNamespace(block_type="paragraph", value="Glossary"),
            SimpleNamespace(block_type="paragraph", value="Glossary."),
            SimpleNamespace(block_type="links", value=first_links),
            SimpleNamespace(block_type="links", value=short_second_links),
            SimpleNamespace(block_type="links", value=third_links),
            SimpleNamespace(block_type="links", value={"unrelated": []}),
            SimpleNamespace(block_type="heading", value="Keep heading"),
        ]

        result, page = self._run_petitioners_page_update(body)

        self.assertEqual(
            result,
            (True, "Removed glossary link and sentence, added Definitions link"),
        )
        self.assertEqual(page.body[0], ("paragraph", "Keep this."))
        self.assertEqual(page.body[1], ("paragraph", "A paragraph."))
        self.assertEqual(page.body[2], ("paragraph", "Glossary"))
        self.assertEqual(page.body[3], ("paragraph", ""))
        self.assertEqual(
            page.body[4][1]["links"], [{"title": "Other", "url": "/other"}]
        )
        self.assertEqual(page.body[5][1]["links"][-1]["url"], "/definitions")
        self.assertEqual(page.body[6], ("links", third_links))
        self.assertEqual(page.body[7], ("links", {"unrelated": []}))
        self.assertEqual(page.body[8], ("heading", "Keep heading"))
        page.save_revision.return_value.publish.assert_called_once()

    def test_petitioners_page_update_inserts_and_recognizes_definitions_link(self):
        two_links = {
            "links": [
                {"title": "First", "url": "/first"},
                {"title": "Second", "url": "/second"},
            ]
        }
        result, page = self._run_petitioners_page_update(
            [
                SimpleNamespace(block_type="links", value={"links": []}),
                SimpleNamespace(block_type="links", value=two_links),
            ]
        )
        self.assertTrue(result[0])
        self.assertEqual(page.body[1][1]["links"][1]["url"], "/definitions")

        existing_definitions = {
            "links": [{"title": "Definitions", "url": "/definitions"}]
        }
        body = [
            SimpleNamespace(
                block_type="links",
                value={"links": [{"title": "Other", "url": "/other"}]},
            ),
            SimpleNamespace(block_type="links", value=existing_definitions),
        ]
        result, page = self._run_petitioners_page_update(body)
        self.assertEqual(result, (True, "No updates needed (already correct)"))
        self.assertIs(page.body[1], body[1])

    def test_petitioners_page_update_missing_wrong_type_and_errors(self):
        initializer = DefinitionsPageInitializer()
        with patch.object(Page.objects, "filter") as filter_pages:
            filter_pages.return_value.first.return_value = None
            self.assertEqual(
                initializer._update_petitioners_page(),
                (False, "Guidance for Petitioners page not found"),
            )

            filter_pages.return_value.first.return_value = SimpleNamespace(
                specific=Page()
            )
            self.assertEqual(
                initializer._update_petitioners_page(),
                (False, "Petitioners page is not an EnhancedStandardPage"),
            )

        with patch.object(Page.objects, "filter", side_effect=RuntimeError("database")):
            self.assertEqual(
                initializer._update_petitioners_page(),
                (False, "Error: database"),
            )

    def test_run_skips_existing_script_and_logs_success(self):
        initializer = DefinitionsPageInitializer()
        with patch.object(ExecuteScript, "command_exists", return_value=True):
            self.assertEqual(initializer.run(), 0)

        script_entry = MagicMock()
        with (
            patch.object(ExecuteScript, "command_exists", return_value=False),
            patch.object(ExecuteScript, "create_script", return_value=script_entry),
            patch.object(
                initializer,
                "_update_petitioners_ribbon",
                return_value=(False, "ribbon"),
            ),
            patch.object(
                initializer, "_update_petitioners_page", return_value=(False, "page")
            ),
            patch.object(
                initializer,
                "_update_reference_materials_card",
                return_value=(False, "card"),
            ),
            patch.object(
                initializer, "_recreate_definitions_page", return_value=(False, "defs")
            ),
            patch.object(
                initializer,
                "_delete_petitioners_glossary_page",
                return_value=(False, "glossary"),
            ),
        ):
            self.assertEqual(initializer.run(), 5)

        self.assertEqual(script_entry.execution_status, "SUCCESS")
        self.assertIn("Status: SUCCESS", script_entry.execution_log)
        self.assertIn("Petitioners Ribbon: ribbon", script_entry.execution_log)
        script_entry.save.assert_called_once()

    def test_run_logs_failure_and_reraises(self):
        initializer = DefinitionsPageInitializer()
        script_entry = MagicMock()
        with (
            patch.object(ExecuteScript, "command_exists", return_value=False),
            patch.object(ExecuteScript, "create_script", return_value=script_entry),
            patch.object(
                initializer,
                "_update_petitioners_ribbon",
                side_effect=RuntimeError("update failed"),
            ),
            self.assertRaises(RuntimeError),
        ):
            initializer.run()

        self.assertEqual(script_entry.execution_status, "FAILURE")
        self.assertIn("Error: update failed", script_entry.execution_log)
        script_entry.save.assert_called_once()
