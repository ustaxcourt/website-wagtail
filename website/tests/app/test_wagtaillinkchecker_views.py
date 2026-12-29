from unittest.mock import MagicMock, patch

import pytest
from django.http import Http404
from django.test import RequestFactory
from django.urls import reverse
from wagtail.models import Locale, Page, Site

from app.wagtaillinkchecker import views
from app.wagtaillinkchecker.models import Scan, SitePreferences
from app.wagtaillinkchecker.pagination import paginate


@pytest.fixture
def site(db):
    Locale.objects.get_or_create(language_code="en")
    root = Page.objects.filter(depth=1).first()
    if root is None:
        root = Page.add_root(title="Root", slug="root")
    return Site.objects.create(hostname="linkchecker.example", root_page=root)


@pytest.mark.parametrize(
    "query,expected",
    [
        ("", 1),
        ("?page=2", 2),
        ("?page=not-a-number", 1),
        ("?page=999", 1),
        ("?page=0", 1),
    ],
)
def test_paginate_returns_requested_or_first_page(query, expected):
    request = RequestFactory().get(f"/?{query.lstrip('?')}")

    paginator, page = paginate(request, list(range(75)))

    assert paginator.count == 75
    assert page.number == expected
    assert list(page.object_list) == (
        list(range(50, 75)) if expected == 2 else list(range(50))
    )


@pytest.mark.django_db
def test_index_lists_only_current_site_scans_and_reports_running_status(site):
    completed = Scan.objects.create(site=site, status=Scan.Status.COMPLETED)
    running = Scan.objects.create(site=site, status=Scan.Status.RUNNING)
    other_site = Site.objects.create(hostname="other.example", root_page=site.root_page)
    Scan.objects.create(site=other_site)
    request = RequestFactory().get("/")

    with (
        patch.object(views.Site, "find_for_request", return_value=site),
        patch.object(
            views, "render", side_effect=lambda request, template, context: context
        ),
    ):
        context = views.index(request)

    assert list(context["scans"]) == [running, completed]
    assert list(context["page"]) == [running, completed]
    assert context["scan_running"] is True
    running.status = Scan.Status.COMPLETED
    running.save(update_fields=["status"])
    with (
        patch.object(views.Site, "find_for_request", return_value=site),
        patch.object(
            views, "render", side_effect=lambda request, template, context: context
        ),
    ):
        assert views.index(request)["scan_running"] is False


@pytest.mark.django_db
def test_scan_and_delete_views_handle_existing_and_missing_scans(site):
    scan = Scan.objects.create(site=site, status=Scan.Status.COMPLETED)
    factory = RequestFactory()
    request = factory.get("/")
    with patch.object(
        views,
        "render",
        side_effect=lambda request, template, context: (template, context),
    ):
        template, context = views.scan(request, scan.pk)
        assert template == "wagtaillinkchecker/scan.html"
        assert context["scan"] == scan
        template, context = views.delete(request, scan.pk)
        assert template == "wagtaillinkchecker/delete.html"
        assert context["scan"] == scan
    assert Scan.objects.filter(pk=scan.pk).exists()

    with patch.object(views.messages, "success") as success:
        response = views.delete(factory.post("/"), scan.pk)
    success.assert_called_once()
    assert response.url == reverse("wagtaillinkchecker")
    assert not Scan.objects.filter(pk=scan.pk).exists()
    with pytest.raises(Http404):
        views.scan(request, scan.pk)


@pytest.mark.django_db
def test_settings_get_and_post_create_and_save_preferences_for_site(site):
    factory = RequestFactory()
    with (
        patch.object(views.Site, "find_for_request", return_value=site),
        patch.object(
            views,
            "render",
            side_effect=lambda request, template, context: (template, context),
        ),
    ):
        template, context = views.settings(factory.get("/"))
    assert template == "wagtaillinkchecker/settings.html"
    assert context["form"].instance.site == site
    assert SitePreferences.objects.filter(site=site).count() == 1

    with (
        patch.object(views.Site, "find_for_request", return_value=site),
        patch.object(views.messages, "success") as success,
    ):
        response = views.settings(factory.post("/", {}))
    success.assert_called_once()
    assert response.url == reverse("wagtaillinkchecker_settings")
    assert SitePreferences.objects.filter(site=site).count() == 1


@pytest.mark.django_db
def test_settings_invalid_post_shows_errors_without_saving(site):
    request = RequestFactory().post("/", {})
    invalid_form = MagicMock()
    invalid_form.is_valid.return_value = False

    with (
        patch.object(views.Site, "find_for_request", return_value=site),
        patch.object(
            views, "SitePreferencesForm", side_effect=[MagicMock(), invalid_form]
        ),
        patch.object(views.messages, "error") as error,
        patch.object(
            views,
            "render",
            side_effect=lambda request, template, context: (template, context),
        ),
    ):
        template, context = views.settings(request)

    assert template == "wagtaillinkchecker/settings.html"
    assert context["form"] is invalid_form
    invalid_form.save.assert_not_called()
    error.assert_called_once()


@pytest.mark.django_db
def test_run_scan_does_not_spawn_when_scan_already_running(site):
    Scan.objects.create(site=site, status=Scan.Status.RUNNING)
    with (
        patch.object(views.Site, "find_for_request", return_value=site),
        patch("subprocess.Popen") as popen,
        patch.object(views.time, "sleep") as sleep,
    ):
        response = views.run_scan(RequestFactory().get("/"))

    assert response.url == reverse("wagtaillinkchecker")
    popen.assert_not_called()
    sleep.assert_not_called()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "has_previous_scan,new_scan", [(True, True), (True, False), (False, False)]
)
def test_run_scan_waits_for_new_scan_or_times_out(site, has_previous_scan, new_scan):
    if has_previous_scan:
        Scan.objects.create(site=site, status=Scan.Status.COMPLETED)

    def sleep_and_start_scan(seconds):
        assert seconds == 1.0
        if new_scan:
            Scan.objects.create(site=site)

    with (
        patch.object(views.Site, "find_for_request", return_value=site),
        patch("subprocess.Popen") as popen,
        patch.object(views.time, "sleep", side_effect=sleep_and_start_scan) as sleep,
    ):
        response = views.run_scan(RequestFactory().get("/"))

    assert response.url == reverse("wagtaillinkchecker")
    popen.assert_called_once()
    command = popen.call_args.args[0]
    assert command[1].endswith("/manage.py")
    assert command[2:] == ["linkcheck", "--override_setting"]
    assert (
        popen.call_args.kwargs["env"]["DJANGO_SETTINGS_MODULE"] == "app.settings.test"
    )
    assert sleep.call_count == (1 if new_scan else 5)
