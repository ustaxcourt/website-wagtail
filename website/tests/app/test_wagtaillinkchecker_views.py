from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.wagtaillinkchecker import views


class TestScanView:
    def test_renders_scan(self):
        request = MagicMock()
        scan_object = MagicMock()
        rendered = object()

        with (
            patch.object(
                views, "get_object_or_404", return_value=scan_object
            ) as get_scan,
            patch.object(views, "render", return_value=rendered) as render,
        ):
            result = views.scan(request, scan_pk=12)

        assert result is rendered
        get_scan.assert_called_once_with(views.Scan, pk=12)
        render.assert_called_once_with(
            request, "wagtaillinkchecker/scan.html", {"scan": scan_object}
        )


class TestIndexView:
    @pytest.mark.parametrize("scan_running", [True, False])
    def test_renders_scan_list_and_pagination(self, scan_running):
        request = MagicMock()
        site = MagicMock()
        scan_queryset = MagicMock()
        scans = MagicMock()
        scan_queryset.order_by.return_value = scans
        paginator = MagicMock()
        page = MagicMock()
        rendered = object()
        scans.filter.return_value.exists.return_value = scan_running

        with (
            patch.object(views.Site, "find_for_request", return_value=site),
            patch.object(
                views.Scan.objects, "filter", return_value=scan_queryset
            ) as filter_scans,
            patch.object(views, "paginate", return_value=(paginator, page)) as paginate,
            patch.object(views, "render", return_value=rendered) as render,
        ):
            result = views.index(request)

        assert result is rendered
        filter_scans.assert_called_once_with(site=site)
        scan_queryset.order_by.assert_called_once_with("-scan_started")
        paginate.assert_called_once_with(request, scans)
        scans.filter.assert_called_once_with(status=views.Scan.Status.RUNNING)
        render.assert_called_once_with(
            request,
            "wagtaillinkchecker/index.html",
            {
                "page": page,
                "paginator": paginator,
                "scans": scans,
                "scan_running": scan_running,
            },
        )


class TestDeleteView:
    def test_get_renders_confirmation(self):
        request = SimpleNamespace(method="GET")
        scan_object = MagicMock()
        rendered = object()

        with (
            patch.object(views, "get_object_or_404", return_value=scan_object),
            patch.object(views, "render", return_value=rendered) as render,
        ):
            result = views.delete(request, scan_pk=4)

        assert result is rendered
        scan_object.delete.assert_not_called()
        render.assert_called_once_with(
            request, "wagtaillinkchecker/delete.html", {"scan": scan_object}
        )

    def test_post_deletes_scan_and_redirects(self):
        request = SimpleNamespace(method="POST")
        scan_object = MagicMock()
        redirect_response = object()

        with (
            patch.object(views, "get_object_or_404", return_value=scan_object),
            patch.object(views.messages, "success") as success,
            patch.object(views, "redirect", return_value=redirect_response) as redirect,
        ):
            result = views.delete(request, scan_pk=4)

        assert result is redirect_response
        scan_object.delete.assert_called_once()
        success.assert_called_once()
        redirect.assert_called_once_with("wagtaillinkchecker")


class TestSettingsView:
    def _patch_form(self, forms):
        return patch.object(views, "SitePreferencesForm", side_effect=forms)

    def test_get_renders_preferences_form(self):
        request = SimpleNamespace(method="GET")
        site = MagicMock()
        instance = MagicMock()
        initial_form = MagicMock()
        rendered_form = MagicMock()
        rendered = object()

        with (
            patch.object(views.Site, "find_for_request", return_value=site),
            patch.object(
                views.SitePreferences.objects,
                "get_or_create",
                return_value=(instance, False),
            ),
            self._patch_form([initial_form, rendered_form]) as form_class,
            patch.object(views, "render", return_value=rendered) as render,
        ):
            result = views.settings(request)

        assert result is rendered
        form_class.assert_any_call(instance=instance)
        assert initial_form.instance.site is site
        render.assert_called_once_with(
            request,
            "wagtaillinkchecker/settings.html",
            {"form": rendered_form},
        )

    def test_valid_post_saves_and_redirects(self):
        request = SimpleNamespace(method="POST", POST={"enabled": "on"})
        site = MagicMock()
        instance = MagicMock()
        get_form = MagicMock()
        post_form = MagicMock()
        post_form.is_valid.return_value = True
        redirect_response = object()

        with (
            patch.object(views.Site, "find_for_request", return_value=site),
            patch.object(
                views.SitePreferences.objects,
                "get_or_create",
                return_value=(instance, True),
            ),
            patch.object(
                views.SitePreferences.objects,
                "filter",
                return_value=SimpleNamespace(first=lambda: instance),
            ),
            self._patch_form([get_form, post_form]) as form_class,
            patch.object(views.messages, "success") as success,
            patch.object(views, "redirect", return_value=redirect_response) as redirect,
        ):
            result = views.settings(request)

        assert result is redirect_response
        assert get_form.instance.site is site
        form_class.assert_any_call(request.POST, instance=instance)
        post_form.save.assert_called_once()
        success.assert_called_once()
        redirect.assert_called_once_with("wagtaillinkchecker_settings")

    def test_invalid_post_renders_form_and_reports_error(self):
        request = SimpleNamespace(method="POST", POST={"enabled": "invalid"})
        site = MagicMock()
        instance = MagicMock()
        initial_form = MagicMock()
        invalid_form = MagicMock()
        invalid_form.is_valid.return_value = False
        rendered = object()

        with (
            patch.object(views.Site, "find_for_request", return_value=site),
            patch.object(
                views.SitePreferences.objects,
                "get_or_create",
                return_value=(instance, False),
            ),
            patch.object(
                views.SitePreferences.objects,
                "filter",
                return_value=SimpleNamespace(first=lambda: instance),
            ),
            self._patch_form([initial_form, invalid_form]),
            patch.object(views.messages, "error") as error,
            patch.object(views, "render", return_value=rendered) as render,
        ):
            result = views.settings(request)

        assert result is rendered
        invalid_form.save.assert_not_called()
        error.assert_called_once()
        render.assert_called_once_with(
            request,
            "wagtaillinkchecker/settings.html",
            {"form": invalid_form},
        )


class TestRunScanView:
    def _filter_results(self, *, running=False, starting=None, polling=()):
        running_queryset = MagicMock()
        running_queryset.exists.return_value = running
        starting_queryset = MagicMock()
        starting_queryset.order_by.return_value.first.return_value = starting
        polling_querysets = []
        for result in polling:
            queryset = MagicMock()
            queryset.order_by.return_value.first.return_value = result
            polling_querysets.append(queryset)
        return [running_queryset, starting_queryset, *polling_querysets]

    def test_redirects_without_starting_process_when_scan_is_running(self):
        request = MagicMock()
        site = MagicMock()
        redirect_response = object()
        with (
            patch.object(views.Site, "find_for_request", return_value=site),
            patch.object(
                views.Scan.objects,
                "filter",
                return_value=SimpleNamespace(exists=lambda: True),
            ) as filter_scans,
            patch("subprocess.Popen") as popen,
            patch.object(views, "redirect", return_value=redirect_response) as redirect,
        ):
            result = views.run_scan(request)

        assert result is redirect_response
        filter_scans.assert_called_once_with(
            site=site, status=views.Scan.Status.RUNNING
        )
        popen.assert_not_called()
        redirect.assert_called_once_with("wagtaillinkchecker")

    def test_stops_polling_when_a_new_scan_appears(self):
        request = MagicMock()
        site = MagicMock()
        starting_scan = SimpleNamespace(pk=10)
        latest_scan = SimpleNamespace(pk=11)
        result_sets = self._filter_results(
            starting=starting_scan,
            polling=[latest_scan],
        )
        redirect_response = object()
        with (
            patch.object(views.Site, "find_for_request", return_value=site),
            patch.object(views.Scan.objects, "filter", side_effect=result_sets),
            patch("subprocess.Popen") as popen,
            patch.object(views.time, "sleep") as sleep,
            patch.object(views, "redirect", return_value=redirect_response),
        ):
            result = views.run_scan(request)

        assert result is redirect_response
        popen.assert_called_once()
        sleep.assert_called_once_with(1.0)

    def test_finishes_polling_after_five_attempts_when_no_scan_appears(self):
        request = MagicMock()
        site = MagicMock()
        result_sets = self._filter_results(
            starting=None,
            polling=[None, None, None, None, None],
        )
        with (
            patch.object(views.Site, "find_for_request", return_value=site),
            patch.object(views.Scan.objects, "filter", side_effect=result_sets),
            patch("subprocess.Popen"),
            patch.object(views.time, "sleep") as sleep,
            patch.object(views, "redirect", return_value=object()),
        ):
            views.run_scan(request)

        assert sleep.call_count == 5

    def test_keeps_polling_when_latest_scan_is_the_starting_scan(self):
        request = MagicMock()
        site = MagicMock()
        starting_scan = SimpleNamespace(pk=10)
        result_sets = self._filter_results(
            starting=starting_scan,
            polling=[
                SimpleNamespace(pk=10),
                SimpleNamespace(pk=10),
                SimpleNamespace(pk=10),
                SimpleNamespace(pk=10),
                SimpleNamespace(pk=10),
            ],
        )
        with (
            patch.object(views.Site, "find_for_request", return_value=site),
            patch.object(views.Scan.objects, "filter", side_effect=result_sets),
            patch("subprocess.Popen"),
            patch.object(views.time, "sleep") as sleep,
            patch.object(views, "redirect", return_value=object()),
        ):
            views.run_scan(request)

        assert sleep.call_count == 5
