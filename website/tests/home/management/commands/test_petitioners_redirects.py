from unittest.mock import MagicMock, patch

import pytest
from django.test import TestCase, RequestFactory
from django.http import HttpResponseNotFound
from wagtail.contrib.redirects.models import Redirect
from wagtail.contrib.redirects.middleware import RedirectMiddleware
from wagtail.models import Locale, Page, Site

from home.management.commands.redirects.petitioners_redirect_initializer import (
    PetitionersRedirectInitializer,
)
from home.models.utils.execute_script import ExecuteScript


class TestPetitionersRedirectBehavior(TestCase):
    """Black box tests to verify that configured redirects work correctly."""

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

        petitioners_page = Page(title="Petitioners", slug="petitioners")
        petitioners_start_page = Page(
            title="Petitioners Start", slug="petitioners-start"
        )
        petitioners_before_page = Page(
            title="Petitioners Before", slug="petitioners-before"
        )
        petitioners_during_page = Page(
            title="Petitioners During", slug="petitioners-during"
        )
        petitioners_after_page = Page(
            title="Petitioners After", slug="petitioners-after"
        )
        petitioners_guidance_page = Page(
            title="Petitioners Guidance", slug="petitioners-guidance"
        )
        home_page.add_child(instance=petitioners_page)
        home_page.add_child(instance=petitioners_start_page)
        home_page.add_child(instance=petitioners_before_page)
        home_page.add_child(instance=petitioners_during_page)
        home_page.add_child(instance=petitioners_after_page)
        home_page.add_child(instance=petitioners_guidance_page)

        # Ensure redirects are created before testing
        initializer = PetitionersRedirectInitializer()
        initializer.create()

    def _test_redirect(self, old_path, expected_new_path):
        """Helper method to test redirect behavior."""
        # First check if the redirect exists in the database
        redirect = Redirect.objects.filter(old_path=old_path).first()
        self.assertIsNotNone(
            redirect, f"Redirect should exist in database for {old_path}"
        )
        expected_page_id = Page.objects.get(slug=expected_new_path[1:-1]).id
        self.assertEqual(redirect.redirect_page_id, expected_page_id)

        # Test the redirect middleware directly
        request = self.factory.get(old_path)
        middleware = RedirectMiddleware(lambda _: None)

        # Simulate a 404 response for the middleware to process
        mock_response = HttpResponseNotFound()

        # Process the request through the middleware
        response = middleware.process_response(request, mock_response)

        # Check that the middleware returns a redirect
        self.assertEqual(response.status_code, 301)  # Permanent redirect
        self.assertEqual(response.url, expected_new_path)

    def test_petitioners_redirect(self):
        """Test that /petitioners redirects to /petitioners-guidance."""
        self._test_redirect("/petitioners", "/petitioners-guidance/")

    def test_petitioners_start_redirect(self):
        """Test that /petitioners-start redirects to /petitioners-guidance."""
        self._test_redirect("/petitioners-start", "/petitioners-guidance/")

    def test_petitioners_before_redirect(self):
        """Test that /petitioners-before redirects to /petitioners-guidance."""
        self._test_redirect("/petitioners-before", "/petitioners-guidance/")

    def test_petitioners_during_redirect(self):
        """Test that /petitioners-during redirects to /petitioners-guidance."""
        self._test_redirect("/petitioners-during", "/petitioners-guidance/")

    def test_petitioners_after_redirect(self):
        """Test that /petitioners-after redirects to /petitioners-guidance."""
        self._test_redirect("/petitioners-after", "/petitioners-guidance/")

    def test_redirect_behavior_with_query_parameters(self):
        """Test that redirects work with query parameters (query params are not preserved by default)."""
        request = self.factory.get("/petitioners?test=value")
        middleware = RedirectMiddleware(lambda _: None)
        mock_response = HttpResponseNotFound()
        response = middleware.process_response(request, mock_response)

        self.assertEqual(response.status_code, 301)
        # Note: Wagtail redirects do not preserve query parameters by default
        self.assertEqual(response.url, "/petitioners-guidance/")


class TestCreateRedirectsFromList:
    def test_counts_existing_created_and_failed_redirects(self):
        initializer = PetitionersRedirectInitializer()
        config = {"site": None, "to_page_id": 42, "permanent": True}
        queryset = MagicMock()
        queryset.exists.side_effect = [True, False, RuntimeError("lookup failed")]

        with (
            patch.object(
                Redirect.objects, "filter", return_value=queryset
            ) as filter_redirects,
            patch.object(Redirect.objects, "create") as create_redirect,
        ):
            result = initializer.create_redirects_from_list(
                ["/existing", "/created", "/failed"], config
            )

        assert result == {
            "errors": [
                "  -> ERROR: An unexpected error occurred when creating redirect "
                "'/failed' -> Page ID '42': lookup failed"
            ],
            "successes": 2,
            "total": 3,
        }
        assert filter_redirects.call_count == 3
        create_redirect.assert_called_once_with(
            old_path="/created",
            redirect_page_id=42,
            is_permanent=True,
            site=None,
        )

    def test_catches_redirect_creation_error(self):
        initializer = PetitionersRedirectInitializer()
        config = {"site": "site", "to_page_id": 7, "permanent": False}
        with (
            patch.object(Redirect.objects, "filter") as filter_redirects,
            patch.object(
                Redirect.objects,
                "create",
                side_effect=RuntimeError("create failed"),
            ),
        ):
            filter_redirects.return_value.exists.return_value = False

            result = initializer.create_redirects_from_list(["/bad"], config)

        assert result["successes"] == 0
        assert result["total"] == 1
        assert "create failed" in result["errors"][0]


class TestPetitionersRedirectInitializerCreate:
    def test_create_creates_redirects_for_guidance_page(self):
        initializer = PetitionersRedirectInitializer()
        target_page = MagicMock(id=42)
        with (
            patch.object(Page.objects, "get", return_value=target_page) as get_page,
            patch.object(
                initializer,
                "create_redirects_from_list",
                return_value={"errors": [], "successes": 5, "total": 5},
            ) as create_redirects,
        ):
            initializer.create()

        get_page.assert_called_once_with(url_path="/home/petitioners-guidance/")
        create_redirects.assert_called_once_with(
            [
                "/petitioners",
                "/petitioners-start",
                "/petitioners-before",
                "/petitioners-during",
                "/petitioners-after",
            ],
            {"to_page_id": 42, "permanent": True, "site": None},
        )

    def test_create_raises_when_some_redirects_fail(self):
        initializer = PetitionersRedirectInitializer()
        with (
            patch.object(Page.objects, "get", return_value=MagicMock(id=42)),
            patch.object(
                initializer,
                "create_redirects_from_list",
                return_value={
                    "errors": ["redirect creation failed"],
                    "successes": 4,
                    "total": 5,
                },
            ),
            pytest.raises(
                Exception,
                match="One or more errors occurred creating redirects",
            ),
        ):
            initializer.create()

    def test_create_raises_when_guidance_page_is_missing(self):
        initializer = PetitionersRedirectInitializer()
        with (
            patch.object(Page.objects, "get", return_value=None),
            pytest.raises(
                Exception,
                match="Unable to find page with url_path='/home/petitioners-guidance/'",
            ),
        ):
            initializer.create()


class TestPetitionersRedirectInitializerRun:
    def test_run_skips_existing_script(self):
        initializer = PetitionersRedirectInitializer()
        with patch.object(ExecuteScript, "command_exists", return_value=True):
            assert initializer.run() == 0

    def test_run_records_success(self):
        initializer = PetitionersRedirectInitializer()
        script_entry = MagicMock()
        with (
            patch.object(ExecuteScript, "command_exists", return_value=False),
            patch.object(ExecuteScript, "create_script", return_value=script_entry),
            patch.object(initializer, "create") as create_redirects,
        ):
            result = initializer.run()

        assert result is None
        create_redirects.assert_called_once_with()
        assert script_entry.execution_status == "SUCCESS"
        assert script_entry.execution_log == (
            "Petitioners experience redirects created successfully."
        )
        script_entry.save.assert_called_once()

    def test_run_records_failure_and_reraises(self):
        initializer = PetitionersRedirectInitializer()
        script_entry = MagicMock()
        with (
            patch.object(ExecuteScript, "command_exists", return_value=False),
            patch.object(ExecuteScript, "create_script", return_value=script_entry),
            patch.object(
                initializer, "create", side_effect=RuntimeError("create failed")
            ),
            pytest.raises(RuntimeError, match="create failed"),
        ):
            initializer.run()

        assert script_entry.execution_status == "FAILURE"
        assert script_entry.execution_log == "<strong>Error:</strong> create failed"
        script_entry.save.assert_called_once()
