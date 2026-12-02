from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from wagtail.models import Page, Site

from home.management.commands.pages import home_page as home_page_module
from home.management.commands.pages.home_page import HomePageInitializer
from home.models import HomePage
from home.models.utils.execute_script import ExecuteScript


class TestHomePageInitializerCreate:
    def test_create_returns_when_root_page_is_missing(self):
        initializer = HomePageInitializer()
        with patch.object(Page.objects, "filter") as filter_pages:
            filter_pages.return_value.first.return_value = None

            initializer.create()

        assert filter_pages.call_args.kwargs == {"depth": 1}

    def test_create_returns_when_home_page_already_exists(self):
        initializer = HomePageInitializer()
        root = MagicMock()
        with (
            patch.object(Page.objects, "filter") as filter_pages,
            patch.object(HomePage.objects, "filter") as filter_home_pages,
        ):
            filter_pages.return_value.first.return_value = root
            filter_home_pages.return_value.exists.return_value = True

            initializer.create()

        filter_home_pages.assert_called_once_with(title="Home")

    def _create_homepage(self, *, site, base_url, generated_page=None):
        root = MagicMock()
        created_homepages = []

        class FakeHomePage:
            DoesNotExist = HomePage.DoesNotExist
            objects = SimpleNamespace(
                filter=MagicMock(return_value=SimpleNamespace(exists=lambda: False))
            )

            def __init__(self, **kwargs):
                self.__dict__.update(kwargs)
                self.save_revision = MagicMock(
                    return_value=SimpleNamespace(publish=MagicMock())
                )
                created_homepages.append(self)

        def filter_pages(**kwargs):
            if kwargs == {"depth": 1}:
                return SimpleNamespace(first=lambda: root)
            return SimpleNamespace(first=lambda: generated_page)

        with (
            patch.object(Page.objects, "filter", side_effect=filter_pages),
            patch.object(
                Site.objects,
                "filter",
                return_value=SimpleNamespace(first=lambda: site),
            ),
            patch.object(home_page_module, "HomePage", FakeHomePage),
            patch.object(
                HomePageInitializer,
                "load_image_from_images_dir",
                return_value=SimpleNamespace(id=1),
            ),
            patch.object(home_page_module.settings, "BASE_URL", base_url, create=True),
        ):
            HomePageInitializer().create()

        return root, created_homepages[0]

    @pytest.mark.parametrize(
        ("base_url", "expected_hostname", "expected_port"),
        [
            ("https://localhost:8000", "localhost", 8000),
            ("https://127.0.0.1:8000", "localhost", 8000),
            ("https://www.example.com", "original.example.com", 443),
        ],
    )
    def test_create_publishes_homepage_and_updates_site(
        self, base_url, expected_hostname, expected_port
    ):
        site = SimpleNamespace(
            root_page=None,
            hostname="original.example.com",
            port=443,
            save=MagicMock(),
        )
        generated_page = MagicMock()
        root, homepage = self._create_homepage(
            site=site, base_url=base_url, generated_page=generated_page
        )

        root.add_child.assert_called_once_with(instance=homepage)
        assert homepage.title == "Home"
        assert homepage.slug == "home"
        assert homepage.hero_background_image.id == 1
        assert homepage.save_revision.call_count == 2
        site.save.assert_called_once()
        assert site.root_page is homepage
        assert site.hostname == expected_hostname
        assert site.port == expected_port
        generated_page.delete.assert_called_once()

    def test_create_without_default_site_or_generated_page(self):
        root, homepage = self._create_homepage(
            site=None, base_url="", generated_page=None
        )

        root.add_child.assert_called_once_with(instance=homepage)
        assert homepage.slug == "home"
        assert homepage.save_revision.call_count == 2


class TestHomePageInitializerUpdateAndLookup:
    def test_update_logs_when_homepage_exists(self):
        initializer = HomePageInitializer()
        with patch.object(HomePage.objects, "filter") as filter_home_pages:
            filter_home_pages.return_value.exists.return_value = True

            initializer.update()

        filter_home_pages.assert_called_once_with(title="Home")

    def test_update_returns_when_homepage_does_not_exist(self):
        initializer = HomePageInitializer()
        with patch.object(HomePage.objects, "filter") as filter_home_pages:
            filter_home_pages.return_value.exists.return_value = False

            initializer.update()

        filter_home_pages.assert_called_once_with(title="Home")

    def test_get_page_returns_specific_page(self):
        initializer = HomePageInitializer()
        page = MagicMock()
        page.specific = MagicMock()
        with patch.object(Page.objects, "live") as live_pages:
            live_pages.return_value.filter.return_value.first.return_value = page

            result = initializer.get_page("dawson")

        assert result is page.specific
        live_pages.return_value.filter.assert_called_once_with(slug="dawson")

    def test_get_page_returns_none_when_page_is_not_found(self):
        initializer = HomePageInitializer()
        with patch.object(Page.objects, "live") as live_pages:
            live_pages.return_value.filter.return_value.first.return_value = None

            assert initializer.get_page("missing") is None

    def test_get_page_returns_none_on_does_not_exist(self):
        initializer = HomePageInitializer()
        with patch.object(Page.objects, "live", side_effect=Page.DoesNotExist):
            assert initializer.get_page("missing") is None

    @pytest.mark.parametrize(
        ("environment", "prefix", "expected"),
        [
            ("production", None, "https://dawson.ustaxcourt.gov"),
            ("production", "app", "https://app.dawson.ustaxcourt.gov"),
            ("train", None, "https://test.ef-cms.ustaxcourt.gov"),
            ("train", "app", "https://app.test.ef-cms.ustaxcourt.gov"),
            ("dev", None, "https://dev.ef-cms.ustaxcourt.gov"),
            ("sandbox", "app", "https://app.dev.ef-cms.ustaxcourt.gov"),
        ],
    )
    def test_environment_specific_dawson_url(
        self, monkeypatch, environment, prefix, expected
    ):
        monkeypatch.setattr(home_page_module.settings, "ENVIRONMENT", environment)

        assert (
            HomePageInitializer.get_environment_specific_dawson_url(prefix) == expected
        )


class TestHomePageInitializerUpdateHomePage:
    def _update_homepage(self, homepage):
        initializer = HomePageInitializer()
        documents = {filename: "" for filename in home_page_module.home_page_documents}
        pages = {
            "home": homepage,
            "dawson": SimpleNamespace(pk=1),
            "petitioners-start": SimpleNamespace(pk=2),
            "rules": SimpleNamespace(pk=3),
            "practitioners": SimpleNamespace(pk=4),
            "case-related-forms": SimpleNamespace(pk=5),
        }
        initializer.get_page = MagicMock(side_effect=pages.__getitem__)
        initializer.load_document_from_documents_dir = MagicMock(
            side_effect=[
                SimpleNamespace(pk=index) for index, _ in enumerate(documents, start=10)
            ]
        )

        with patch.object(home_page_module, "home_page_documents", documents):
            initializer.update_home_page()

        return initializer

    def test_updates_homepage_tiles_and_publishes_revision(self):
        homepage = MagicMock()

        initializer = self._update_homepage(homepage)

        assert len(homepage.quick_access_tiles) == 9
        assert len(homepage.full_width_quick_access_tile) == 1
        assert homepage.quick_access_tiles[0]["value"]["title"] == (
            "Begin the Petition Filing Process"
        )
        assert homepage.full_width_quick_access_tile[0]["value"]["title"] == (
            "Find a Case, Order, Opinion or Practitioner"
        )
        homepage.save_revision.return_value.publish.assert_called_once()
        assert initializer.load_document_from_documents_dir.call_count == len(
            home_page_module.home_page_documents
        )
        assert initializer.get_page.call_args_list[-1].args == ("home",)

    def test_logs_warning_when_homepage_is_not_found(self):
        initializer = self._update_homepage(None)

        initializer.get_page.assert_called_with("home")


class TestHomePageInitializerRun:
    def test_run_skips_when_script_already_exists(self):
        initializer = HomePageInitializer()
        with patch.object(ExecuteScript, "command_exists", return_value=True):
            assert initializer.run() == 0

    def test_run_records_success(self):
        initializer = HomePageInitializer()
        script_entry = MagicMock()
        with (
            patch.object(ExecuteScript, "command_exists", return_value=False),
            patch.object(ExecuteScript, "create_script", return_value=script_entry),
            patch.object(initializer, "update_home_page"),
        ):
            initializer.run()

        assert script_entry.execution_status == "SUCCESS"
        assert script_entry.execution_log == "HomePage updated for homepage redesign"
        script_entry.save.assert_called_once()

    @pytest.mark.parametrize(
        ("error", "expected_status", "expected_fragment"),
        [
            (
                HomePage.DoesNotExist("missing"),
                "FAILURE",
                "HomePage settings not found in database",
            ),
            (
                DatabaseError("database unavailable"),
                "FAILURE",
                "Database error occurred while updating homepage",
            ),
            (
                ValidationError("invalid data"),
                "FAILURE",
                "Validation error occurred while saving homepage",
            ),
            (
                RuntimeError("unexpected failure"),
                "FAILURE",
                "Unexpected error during homepage update: RuntimeError",
            ),
        ],
    )
    def test_run_records_failure_and_reraises(
        self, error, expected_status, expected_fragment
    ):
        initializer = HomePageInitializer()
        script_entry = MagicMock()
        with (
            patch.object(ExecuteScript, "command_exists", return_value=False),
            patch.object(ExecuteScript, "create_script", return_value=script_entry),
            patch.object(initializer, "update_home_page", side_effect=error),
            pytest.raises(type(error)),
        ):
            initializer.run()

        assert script_entry.execution_status == expected_status
        assert expected_fragment in script_entry.execution_log
        assert "<strong>" in script_entry.execution_log
        script_entry.save.assert_called_once()
