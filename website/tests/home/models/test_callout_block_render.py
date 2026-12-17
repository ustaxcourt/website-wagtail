"""
Regression test for WAG-1259: VariableDoesNotExist when a Callout Block is
rendered inside a Card Tiles page (or any page that uses enhanced_body.html).

The bug was caused by `callout_block.html` using `block.value|default:self`,
where `self` is not in the template context when the template is rendered via
`{% include "callout_block.html" with block=block %}`.
"""

from django.test import TestCase, RequestFactory, override_settings
from wagtail.models import Locale, Page, Site

from home.models.pages.enhanced_standard import EnhancedStandardPage
from home.models.pages.petitioner_experience import PetitionerExperiencePage


@override_settings(
    GITHUB_SHA="test1234567",
    STATICFILES_STORAGE="django.contrib.staticfiles.storage.StaticFilesStorage",
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class CalloutBlockRenderTest(TestCase):
    """Verify that an EnhancedStandardPage with a callout block renders without error."""

    def setUp(self):
        self.factory = RequestFactory()

        Locale.objects.get_or_create(language_code="en")

        root_page = Page.objects.filter(depth=1).first()
        if root_page is None:
            root_page = Page.add_root(title="Root", slug="root")

        home_page = Page(title="Home", slug="home-callout-test")
        root_page.add_child(instance=home_page)

        Site.objects.get_or_create(
            hostname="localhost",
            defaults={"root_page": home_page, "is_default_site": True},
        )

        self.page = EnhancedStandardPage(
            title="Callout Test Page",
            slug="callout-test-page",
            body=[
                {
                    "type": "callout",
                    "value": {
                        "heading": "QA Test",
                        "text": "<p>Testing</p>",
                        "callout_type": "info",
                    },
                }
            ],
        )
        home_page.add_child(instance=self.page)

    def test_callout_block_renders_without_variable_does_not_exist(self):
        """Page with a callout block in body must return HTTP 200."""
        request = self.factory.get(self.page.url)
        request.site = Site.objects.get(is_default_site=True)
        response = self.page.serve(request)
        rendered = response.render()
        self.assertEqual(rendered.status_code, 200)

    def test_callout_block_content_appears_in_response(self):
        """Callout heading and text must appear in the rendered HTML."""
        request = self.factory.get(self.page.url)
        request.site = Site.objects.get(is_default_site=True)
        response = self.page.serve(request)
        rendered = response.render()
        content = rendered.content.decode()
        self.assertIn("QA Test", content)
        self.assertIn("styled-callout", content)


@override_settings(
    GITHUB_SHA="test1234567",
    STATICFILES_STORAGE="django.contrib.staticfiles.storage.StaticFilesStorage",
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class CalloutBlockInCardTilesDefaultContentRenderTest(TestCase):
    """
    Verify that a callout block inside a Card Tiles default_content renders
    without VariableDoesNotExist. This is the exact scenario reported in WAG-1259.
    """

    def setUp(self):
        self.factory = RequestFactory()

        Locale.objects.get_or_create(language_code="en")

        root_page = Page.objects.filter(depth=1).first()
        if root_page is None:
            root_page = Page.add_root(title="Root", slug="root")

        home_page = Page(title="Home", slug="home-ct-callout-test")
        root_page.add_child(instance=home_page)

        Site.objects.get_or_create(
            hostname="localhost",
            defaults={"root_page": home_page, "is_default_site": True},
        )

        self.page = EnhancedStandardPage(
            title="Card Tiles Callout Test Page",
            slug="card-tiles-callout-test-page",
            body=[
                {
                    "type": "card_tiles",
                    "value": {
                        "tiles": [
                            {
                                "icon": 1,
                                "icon_direction": "top",
                                "card_header": "Test Card",
                                "link": [
                                    {
                                        "type": "external_url",
                                        "value": "https://example.com",
                                    }
                                ],
                                "card_hover": True,
                            }
                        ],
                        "default_content": [
                            {
                                "type": "callout",
                                "value": {
                                    "heading": "Default Content Callout",
                                    "text": "<p>Inside callout</p>",
                                    "callout_type": "info",
                                },
                            }
                        ],
                    },
                }
            ],
        )
        home_page.add_child(instance=self.page)

    def test_callout_in_card_tiles_default_content_renders_without_error(self):
        """Page with a callout in card tiles default_content must return HTTP 200."""
        request = self.factory.get(self.page.url)
        request.site = Site.objects.get(is_default_site=True)
        response = self.page.serve(request)
        rendered = response.render()
        self.assertEqual(rendered.status_code, 200)

    def test_callout_in_card_tiles_content_appears_in_response(self):
        """Callout heading must appear in the rendered HTML."""
        request = self.factory.get(self.page.url)
        request.site = Site.objects.get(is_default_site=True)
        response = self.page.serve(request)
        rendered = response.render()
        content = rendered.content.decode()
        self.assertIn("Default Content Callout", content)


@override_settings(
    GITHUB_SHA="test1234567",
    STATICFILES_STORAGE="django.contrib.staticfiles.storage.StaticFilesStorage",
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class CalloutBlockAnnouncementTest(TestCase):
    """Petitioner Experience pages announce callouts as notes (like the e-file
    guide's banner); every other page keeps the focusable region."""

    def setUp(self):
        self.factory = RequestFactory()
        Locale.objects.get_or_create(language_code="en")
        root_page = Page.objects.filter(depth=1).first()
        if root_page is None:
            root_page = Page.add_root(title="Root", slug="root")
        home_page = Page(title="Home", slug="home-callout-announce")
        root_page.add_child(instance=home_page)
        Site.objects.get_or_create(
            hostname="localhost",
            defaults={"root_page": home_page, "is_default_site": True},
        )
        self.home_page = home_page
        self.body = [
            {
                "type": "callout",
                "value": {
                    "heading": "Heads Up",
                    "text": "<p>Testing</p>",
                    "callout_type": "warning",
                },
            }
        ]

    def _render(self, page):
        request = self.factory.get(page.url)
        request.site = Site.objects.get(is_default_site=True)
        return page.serve(request).render().content.decode()

    def test_petitioner_experience_page_callout_is_a_note_with_type_label(self):
        page = PetitionerExperiencePage(
            title="PE Callout", slug="pe-callout", body=self.body
        )
        self.home_page.add_child(instance=page)

        content = self._render(page)

        self.assertIn('role="note"', content)
        # The hidden type label, heading and text are read once each; an aria-label
        # would make the screen reader announce the title twice.
        self.assertNotIn("type banner title reads", content)
        self.assertIn('<span class="usa-sr-only">Warning</span>', content)
        self.assertNotIn('role="region" tabindex="0"', content)

    def test_other_pages_keep_the_focusable_region(self):
        page = EnhancedStandardPage(
            title="Std Callout", slug="std-callout", body=self.body
        )
        self.home_page.add_child(instance=page)

        content = self._render(page)

        self.assertIn('role="region" tabindex="0"', content)
        self.assertIn('aria-label="warning type banner title reads Heads Up"', content)
        self.assertNotIn('role="note"', content)
        self.assertNotIn('<span class="usa-sr-only">Warning</span>', content)

    def test_only_petitioner_experience_pages_get_the_scoping_class(self):
        """The PE-only spacing is scoped by this wrapper class."""
        pe = PetitionerExperiencePage(title="PE Scope", slug="pe-scope", body=self.body)
        self.home_page.add_child(instance=pe)
        std = EnhancedStandardPage(title="Std Scope", slug="std-scope", body=self.body)
        self.home_page.add_child(instance=std)

        wrapper = r'class="enhanced-page[^"]*petitioner-experience-page'
        self.assertRegex(self._render(pe), wrapper)
        self.assertNotRegex(self._render(std), wrapper)
