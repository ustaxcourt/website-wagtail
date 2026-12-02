from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from home.management.commands.snippets import (
    call_to_action_box as call_to_action_module,
)
from home.management.commands.snippets.call_to_action_box import (
    CallToActionBoxInitializer,
    snippet_name,
)
from home.models import CallToActionBox
from home.models.utils.execute_script import ExecuteScript


def _button_payload(text, url, icon=None, icon_location="before", style="primary"):
    return [
        {
            "type": "button",
            "value": {
                "icon": icon,
                "icon_location": icon_location,
                "text": text,
                "url": [
                    {
                        "type": "external_url",
                        "value": url,
                        "id": "9c7f0c22-5f0f-4ac6-bd4e-0adbb0a7d2c1",
                    }
                ],
                "style": style,
                "button_hover": True,
            },
            "id": "f5dcb1fa-3c3a-4b6c-b8f0-0d2f0126d1d0",
        }
    ]


@pytest.mark.django_db
def test_update_preserves_unrelated_cta_boxes():
    CallToActionBox.objects.create(
        header="Unrelated CTA",
        body="Keep me",
        buttons=_button_payload("Read more", "https://example.com/keep-me"),
    )
    CallToActionBox.objects.create(
        header=snippet_name,
        body="Old body",
        buttons=_button_payload("Old CTA", "https://example.com/old-cta"),
    )

    initializer = CallToActionBoxInitializer()
    with patch.object(
        CallToActionBoxInitializer,
        "_get_arrow_forward_document",
        return_value=(SimpleNamespace(pk=99), ""),
    ):
        initializer.update()

    assert CallToActionBox.objects.filter(header="Unrelated CTA").count() == 1
    updated_box = CallToActionBox.objects.get(header=snippet_name)
    assert updated_box.body == (
        "Once you have your documents ready, start your petition through DAWSON, "
        "the Court's electronic filing system."
    )


class TestGetArrowForwardDocument:
    def test_returns_existing_document(self):
        initializer = CallToActionBoxInitializer()
        document = SimpleNamespace(pk=17)
        with (
            patch.object(
                call_to_action_module.Document.objects, "filter"
            ) as filter_documents,
            patch.object(
                call_to_action_module.settings,
                "BASE_URL",
                "https://example.com",
                create=True,
            ),
        ):
            filter_documents.return_value.first.return_value = document

            result = initializer._get_arrow_forward_document()

        assert result == (document, "https://example.com")
        filter_documents.assert_called_once_with(title="Arrow Forward")

    def test_loads_document_when_not_found(self):
        initializer = CallToActionBoxInitializer()
        document = SimpleNamespace(pk=22)
        with (
            patch.object(
                call_to_action_module.Document.objects, "filter"
            ) as filter_documents,
            patch.object(call_to_action_module.settings, "BASE_URL", "", create=True),
            patch.object(
                initializer,
                "load_document_from_documents_dir",
                return_value=document,
            ) as load_document,
        ):
            filter_documents.return_value.first.return_value = None

            result = initializer._get_arrow_forward_document()

        assert result == (document, "")
        load_document.assert_called_once_with(
            subdirectory=None,
            filename="arrow_forward.svg",
            title="Arrow Forward",
        )


class TestBuildCallToActionBox:
    def test_builds_cta_payload(self):
        initializer = CallToActionBoxInitializer()
        arrow_document = SimpleNamespace(pk=42)
        with (
            patch.object(
                initializer,
                "_get_arrow_forward_document",
                return_value=(arrow_document, "https://example.com/base/"),
            ),
            patch.object(
                call_to_action_module,
                "CallToActionBox",
                side_effect=lambda **values: SimpleNamespace(**values),
            ),
        ):
            box = initializer._build_call_to_action_box()

        assert box.header == snippet_name
        assert box.body == (
            "Once you have your documents ready, start your petition through DAWSON, "
            "the Court's electronic filing system."
        )
        assert len(box.buttons) == 2
        assert box.buttons[0]["value"]["icon"] is None
        assert box.buttons[0]["value"]["url"][0]["value"] == (
            "https://example.com/petitioners-prepare-to-file"
        )
        assert box.buttons[1]["value"]["icon"] == 42
        assert box.buttons[1]["value"]["icon_location"] == "after"
        assert box.buttons[1]["value"]["url"][0]["value"] == (
            "https://app.dawson.ustaxcourt.gov/login"
        )


class TestUpsertCallToActionBox:
    def test_creates_box_when_missing(self):
        initializer = CallToActionBoxInitializer()
        new_box = MagicMock()
        with (
            patch.object(CallToActionBox.objects, "filter") as filter_boxes,
            patch.object(
                initializer, "_build_call_to_action_box", return_value=new_box
            ) as build_box,
        ):
            filter_boxes.return_value.first.return_value = None

            initializer._upsert_call_to_action_box()

        filter_boxes.assert_called_once_with(header=snippet_name)
        build_box.assert_called_once_with()
        new_box.save.assert_called_once()

    def test_updates_existing_box(self):
        initializer = CallToActionBoxInitializer()
        existing_box = MagicMock()
        updated_box = SimpleNamespace(
            body="Updated body",
            buttons=[{"type": "button", "value": {"text": "Updated"}}],
        )
        with (
            patch.object(CallToActionBox.objects, "filter") as filter_boxes,
            patch.object(
                initializer, "_build_call_to_action_box", return_value=updated_box
            ) as build_box,
        ):
            filter_boxes.return_value.first.return_value = existing_box

            initializer._upsert_call_to_action_box()

        build_box.assert_called_once_with()
        assert existing_box.body == "Updated body"
        assert existing_box.buttons == updated_box.buttons
        existing_box.save.assert_called_once()

    @pytest.mark.parametrize("method_name", ["create", "update"])
    def test_create_and_update_delegate_to_upsert(self, method_name):
        initializer = CallToActionBoxInitializer()
        with patch.object(initializer, "_upsert_call_to_action_box") as upsert:
            getattr(initializer, method_name)()

        upsert.assert_called_once_with()


class TestRunCallToActionBox:
    def test_run_skips_existing_script(self):
        initializer = CallToActionBoxInitializer()
        with patch.object(ExecuteScript, "command_exists", return_value=True):
            assert initializer.run() == 0

    def test_run_records_success(self):
        initializer = CallToActionBoxInitializer()
        script_entry = MagicMock()
        with (
            patch.object(ExecuteScript, "command_exists", return_value=False),
            patch.object(ExecuteScript, "create_script", return_value=script_entry),
            patch.object(initializer, "update") as update,
        ):
            result = initializer.run()

        assert result is None
        update.assert_called_once_with()
        assert script_entry.execution_status == "SUCCESS"
        assert script_entry.execution_log == (
            "Call to Action Box updated for Petition Experience redesign"
        )
        script_entry.save.assert_called_once()

    def test_run_records_failure_and_reraises(self):
        initializer = CallToActionBoxInitializer()
        script_entry = MagicMock()
        with (
            patch.object(ExecuteScript, "command_exists", return_value=False),
            patch.object(ExecuteScript, "create_script", return_value=script_entry),
            patch.object(
                initializer, "update", side_effect=RuntimeError("update failed")
            ),
            pytest.raises(RuntimeError, match="update failed"),
        ):
            initializer.run()

        assert script_entry.execution_status == "FAILURE"
        assert script_entry.execution_log == ("<strong>Error:</strong> update failed")
        script_entry.save.assert_called_once()
