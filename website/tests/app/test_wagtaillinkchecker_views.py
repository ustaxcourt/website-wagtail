"""Tests for app/wagtaillinkchecker/views.py"""

import pytest
from django.urls import reverse
from wagtail.models import Locale, Page, Site

from app.wagtaillinkchecker.models import Scan


@pytest.fixture
def scan(db):
    Locale.objects.get_or_create(language_code="en")
    root_page = Page.objects.filter(depth=1).first() or Page.add_root(
        title="Root", slug="root"
    )
    site, _ = Site.objects.get_or_create(
        hostname="testserver-linkchecker-views",
        defaults={"root_page": root_page, "is_default_site": False, "port": 80},
    )
    return Scan.objects.create(site=site)


@pytest.fixture
def admin_client(client, django_user_model, settings):
    # Rendering a Wagtail admin page needs a GITHUB_SHA (app.context_processors)
    # and plain static storage (no collectstatic manifest in tests).
    settings.GITHUB_SHA = "0000000"
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
    admin = django_user_model.objects.create_superuser(
        username="linkchecker_admin", email="admin@example.com"
    )
    client.force_login(admin)
    return client


class TestDelete:
    def test_get_renders_confirmation_page(self, admin_client, scan):
        """Regression: the template used to include wagtailadmin/pages/_editor_js.html,
        which Wagtail 8.0 removed, so the confirmation page raised TemplateDoesNotExist."""
        response = admin_client.get(
            reverse("wagtaillinkchecker_delete", kwargs={"scan_pk": scan.pk})
        )

        assert response.status_code == 200
        assert b"Are you sure you want to delete these scan results?" in (
            response.content
        )
        assert Scan.objects.filter(pk=scan.pk).exists()

    def test_post_deletes_scan_and_redirects_to_index(self, admin_client, scan):
        response = admin_client.post(
            reverse("wagtaillinkchecker_delete", kwargs={"scan_pk": scan.pk})
        )

        assert response.status_code == 302
        assert response.url == reverse("wagtaillinkchecker")
        assert not Scan.objects.filter(pk=scan.pk).exists()
