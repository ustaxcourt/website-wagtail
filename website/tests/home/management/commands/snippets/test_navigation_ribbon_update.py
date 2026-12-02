from types import SimpleNamespace
from unittest.mock import MagicMock, call, patch

import pytest

from home.management.commands.snippets import (
    navigation_ribbon_update as navigation_ribbon_module,
)
from home.management.commands.snippets.navigation_ribbon_update import (
    NavigationRibbonUpdater,
    ribbon_snippet_name,
)
from home.models import IconCategories, NavigationRibbon
from home.models.utils.execute_script import ExecuteScript


class TestNavigationRibbonUpdater:
    def test_update_returns_when_ribbon_does_not_exist(self):
        updater = NavigationRibbonUpdater()
        with patch.object(NavigationRibbon.objects, "filter") as filter_ribbons:
            filter_ribbons.return_value.exists.return_value = False

            updater.update()

        filter_ribbons.assert_called_once_with(name=ribbon_snippet_name)

    def test_update_replaces_old_links_and_publishes_new_ribbon_revision(self):
        updater = NavigationRibbonUpdater()
        ribbon = MagicMock()
        old_links = [MagicMock(), MagicMock()]
        new_links = [MagicMock() for _ in range(6)]
        link_model = MagicMock(side_effect=new_links)
        link_model.objects = SimpleNamespace(filter=MagicMock(return_value=old_links))

        with (
            patch.object(NavigationRibbon.objects, "filter") as filter_ribbons,
            patch.object(navigation_ribbon_module, "NavigationRibbonLink", link_model),
        ):
            filter_ribbons.return_value.exists.return_value = True
            filter_ribbons.return_value.first.return_value = ribbon

            updater.update()

        assert filter_ribbons.call_count == 2
        assert filter_ribbons.call_args_list == [
            call(name=ribbon_snippet_name),
            call(name=ribbon_snippet_name),
        ]
        link_model.objects.filter.assert_called_once_with(navigation_ribbon=ribbon)
        for old_link in old_links:
            old_link.delete.assert_called_once()

        expected_links = [
            {
                "navigation_ribbon": ribbon,
                "title": "Guidance for Self-Represented Petitioners",
                "icon": IconCategories.SIGNPOST,
                "url": "/petitioners-guidance",
                "sort_order": 0,
            },
            {
                "navigation_ribbon": ribbon,
                "title": "Process and Timeline",
                "icon": IconCategories.TIMELINE,
                "url": "/petitioners-timeline",
                "sort_order": 1,
            },
            {
                "navigation_ribbon": ribbon,
                "title": "Prepare to File",
                "icon": IconCategories.NOTES,
                "url": "/petitioners-prepare-to-file",
                "sort_order": 2,
            },
            {
                "navigation_ribbon": ribbon,
                "title": "Forms",
                "icon": IconCategories.FORMS,
                "url": "/petitioners-forms",
                "sort_order": 3,
            },
            {
                "navigation_ribbon": ribbon,
                "title": "Help",
                "icon": IconCategories.HELP,
                "url": "/petitioners-help",
                "sort_order": 4,
            },
            {
                "navigation_ribbon": ribbon,
                "title": "DAWSON LOG-IN",
                "icon": IconCategories.DAWSON,
                "url": "https://app.dawson.ustaxcourt.gov/login",
                "sort_order": 5,
            },
        ]
        assert link_model.call_args_list == [call(**link) for link in expected_links]
        assert link_model.call_count == 6
        for link in new_links:
            link.save.assert_called_once()

        ribbon.save_revision.return_value.publish.assert_called_once()
        assert updater.model is ribbon


class TestNavigationRibbonUpdaterRun:
    def test_run_skips_existing_script(self):
        updater = NavigationRibbonUpdater()
        with patch.object(ExecuteScript, "command_exists", return_value=True):
            assert updater.run() == 0

    def test_run_records_success(self):
        updater = NavigationRibbonUpdater()
        script_entry = MagicMock()
        with (
            patch.object(ExecuteScript, "command_exists", return_value=False),
            patch.object(ExecuteScript, "create_script", return_value=script_entry),
            patch.object(updater, "update") as update,
        ):
            result = updater.run()

        assert result is None
        update.assert_called_once_with()
        assert script_entry.execution_status == "SUCCESS"
        assert script_entry.execution_log == (
            "Guidance for Petitioners Navigation Ribbon updated for "
            "Petition Experience redesign"
        )
        script_entry.save.assert_called_once()

    def test_run_records_failure_and_reraises(self):
        updater = NavigationRibbonUpdater()
        script_entry = MagicMock()
        with (
            patch.object(ExecuteScript, "command_exists", return_value=False),
            patch.object(ExecuteScript, "create_script", return_value=script_entry),
            patch.object(updater, "update", side_effect=RuntimeError("update failed")),
            pytest.raises(RuntimeError, match="update failed"),
        ):
            updater.run()

        assert script_entry.execution_status == "FAILURE"
        assert script_entry.execution_log == "<strong>Error:</strong> update failed"
        script_entry.save.assert_called_once()
