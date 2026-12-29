from unittest.mock import MagicMock, patch

import pytest
from django.core.exceptions import ValidationError
from django.test import RequestFactory
from django.urls import reverse
from wagtail import blocks
from wagtail.documents.models import Document
from wagtail.models import Collection, Page

from home.blocks import NoCaptionTypedTableBlock, SVGChooserBlock
from home.models.custom_blocks.add_entry_above_view import add_entry_above_view
from home.models.custom_blocks.link import LinkBlock


def test_table_discards_caption_but_preserves_data():
    block = NoCaptionTypedTableBlock([("text", blocks.CharBlock())])
    value = block.to_python(
        {
            "caption": "Hidden caption",
            "columns": [{"type": "text", "heading": "Name"}],
            "rows": [{"values": ["Clinic"]}],
        }
    )

    assert value.caption == ""
    assert block.get_prep_value(value) == {
        "caption": "",
        "columns": [{"type": "text", "heading": "Name"}],
        "rows": [{"values": ["Clinic"]}],
    }


def test_table_form_data_discards_caption_but_preserves_data():
    block = NoCaptionTypedTableBlock([("text", blocks.CharBlock())])
    data = {
        "table-caption": "Hidden caption",
        "table-column-count": "1",
        "table-column-0-type": "text",
        "table-column-0-order": "0",
        "table-column-0-heading": "Name",
        "table-column-0-deleted": "",
        "table-row-count": "1",
        "table-row-0-order": "0",
        "table-row-0-deleted": "",
        "table-cell-0-0": "Clinic",
    }

    value = block.value_from_datadict(data, {}, "table")

    assert value.caption == ""
    assert block.get_prep_value(value)["rows"] == [{"values": ["Clinic"]}]


@pytest.fixture
def make_document(db):
    collection = Collection.get_first_root_node() or Collection.add_root(name="Root")

    def create(filename):
        return Document.objects.create(
            title="Document", file=filename, collection=collection
        )

    return create


@pytest.mark.parametrize("filename", ["icons/arrow.svg", "icons/ARROW.SVG"])
def test_svg_chooser_accepts_svg_files(filename, make_document):
    block = SVGChooserBlock()
    document = make_document(filename)
    value = block.to_python({"svg_file": document.pk})

    assert block.clean(value)["svg_file"] == document


def test_svg_chooser_rejects_non_svg_files(make_document):
    block = SVGChooserBlock()
    value = block.to_python({"svg_file": make_document("icon.png").pk})

    with pytest.raises(ValidationError, match="Incorrect file type"):
        block.clean(value)


@pytest.mark.parametrize(
    "field,value",
    [
        ("url", "https://example.com"),
        ("text_only", True),
        ("document", "document.pdf"),
        ("video", "video.mp4"),
    ],
)
def test_link_block_accepts_exactly_one_destination(field, value, make_document):
    block = LinkBlock()
    expected = make_document(value) if field in ("document", "video") else value
    raw_value = expected.pk if field in ("document", "video") else expected
    value = block.to_python({"title": "Resources", field: raw_value})

    cleaned = block.clean(value)

    assert cleaned[field] == expected


@pytest.mark.parametrize(
    "values", [{}, {"url": "https://example.com", "text_only": True}]
)
def test_link_block_rejects_missing_or_multiple_destinations(values):
    block = LinkBlock()
    value = block.to_python({"title": "Resources", **values})

    with pytest.raises(ValidationError, match="Exactly one"):
        block.clean(value)


@pytest.mark.parametrize("unpublished", [True, False])
def test_add_entry_uses_latest_revision_or_live_page(unpublished):
    request = RequestFactory().post("/admin/add-entry/")
    page = MagicMock()
    page.has_unpublished_changes = unpublished
    home_page = MagicMock(id=42)
    page.specific = home_page
    page.get_latest_revision_as_object.return_value = home_page
    entry = home_page.entries.get.return_value

    with (
        patch.object(Page.objects, "get", return_value=page) as get_page,
        patch(
            "home.models.custom_blocks.add_entry_above_view.messages.success"
        ) as success,
    ):
        response = add_entry_above_view(request, sort_order=3, page_id=42)

    get_page.assert_called_once_with(id=42)
    assert page.get_latest_revision_as_object.call_count == int(unpublished)
    home_page.entries.get.assert_called_once_with(sort_order=3)
    entry.add_entry_above_me.assert_called_once_with(sort_order=3, request=request)
    success.assert_called_once()
    assert (
        response.url
        == f"{reverse('wagtailadmin_pages:edit', args=[42])}#inline_child_entries-3"
    )


@pytest.mark.parametrize("referer", [None, "/admin/pages/"])
def test_add_entry_missing_page_redirects_to_referer_or_admin(referer):
    request = RequestFactory().post("/admin/add-entry/")
    if referer is not None:
        request.META["HTTP_REFERER"] = referer

    with (
        patch.object(Page.objects, "get", side_effect=Page.DoesNotExist),
        patch("home.models.custom_blocks.add_entry_above_view.messages.error") as error,
    ):
        response = add_entry_above_view(request, sort_order=3, page_id=999)

    error.assert_called_once_with(request, "The page was not found.")
    assert response.url == (referer or "/admin/")
