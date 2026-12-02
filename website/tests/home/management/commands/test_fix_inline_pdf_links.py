"""Tests for fix_inline_pdf_links management command helper methods."""

from io import StringIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from home.management.commands.fix_inline_pdf_links import Command


class TestProcessHtmlContent:
    def _make_cmd(self):
        cmd = Command.__new__(Command)
        cmd.Document = MagicMock()
        cmd.page_replacements = []
        cmd.dry_run = False
        cmd.verbose = False
        cmd.stdout = StringIO()
        cmd.style = MagicMock()
        cmd.style.SUCCESS = lambda s: s
        cmd.style.WARNING = lambda s: s
        return cmd

    def test_returns_unchanged_when_no_pdf_link(self):
        cmd = self._make_cmd()
        html = "<p>No links here</p>"
        result, count = cmd.process_html_content(html)
        assert result == html
        assert count == 0

    def test_returns_unchanged_when_empty(self):
        cmd = self._make_cmd()
        result, count = cmd.process_html_content("")
        assert result == ""
        assert count == 0

    def test_replaces_pdf_link_when_document_found(self):
        cmd = self._make_cmd()
        mock_doc = MagicMock()
        mock_doc.id = 42
        mock_doc.title = "Test Document"
        cmd.find_document_by_filename = MagicMock(return_value=mock_doc)
        html = '<p><a href="/docs/test.pdf">Download</a></p>'
        result, count = cmd.process_html_content(html)
        assert count == 1
        assert 'linktype="document"' in result
        assert 'id="42"' in result

    def test_does_not_replace_when_document_not_found(self):
        cmd = self._make_cmd()
        cmd.find_document_by_filename = MagicMock(return_value=None)
        html = '<p><a href="/docs/missing.pdf">Download</a></p>'
        result, count = cmd.process_html_content(html)
        assert count == 0

    def test_dry_run_still_replaces_link_in_html(self):
        cmd = self._make_cmd()
        cmd.dry_run = True
        mock_doc = MagicMock()
        mock_doc.id = 5
        mock_doc.title = "Doc"
        cmd.find_document_by_filename = MagicMock(return_value=mock_doc)
        html = '<p><a href="/docs/test.pdf">Download</a></p>'
        result, count = cmd.process_html_content(html)
        assert count == 1
        # In dry-run, HTML is still updated (dry-run prevents DB save, not HTML transform)
        assert 'linktype="document"' in result


class TestProcessStructBlock:
    def _make_cmd(self):
        cmd = Command.__new__(Command)
        cmd.Document = MagicMock()
        cmd.page_replacements = []
        cmd.dry_run = False
        cmd.verbose = False
        cmd.stdout = StringIO()
        cmd.style = MagicMock()
        cmd.style.SUCCESS = lambda s: s
        return cmd

    def test_string_value_no_pdf_link(self):
        cmd = self._make_cmd()
        struct = {"title": "Hello world"}
        result = cmd.process_struct_block(struct)
        assert result == 0


class TestProcessListBlock:
    def _make_cmd(self):
        cmd = Command.__new__(Command)
        cmd.Document = MagicMock()
        cmd.page_replacements = []
        cmd.dry_run = False
        cmd.verbose = False
        cmd.stdout = StringIO()
        cmd.style = MagicMock()
        cmd.style.SUCCESS = lambda s: s
        return cmd

    def test_empty_list_returns_zero(self):
        cmd = self._make_cmd()
        result = cmd.process_list_block([])
        assert result == 0

    def test_string_item_no_pdf(self):
        cmd = self._make_cmd()
        result = cmd.process_list_block(["plain text"])
        assert result == 0

    def test_dict_item_processed(self):
        cmd = self._make_cmd()
        # Dict items are passed to process_struct_block
        result = cmd.process_list_block([{"title": "hello"}])
        assert result == 0

    def test_list_item_nested(self):
        cmd = self._make_cmd()
        # Nested lists
        result = cmd.process_list_block([["inner text"]])
        assert result == 0

    def test_richtext_item_replaced_when_found(self):
        from wagtail.rich_text import RichText

        cmd = self._make_cmd()
        mock_doc = MagicMock()
        mock_doc.id = 10
        mock_doc.title = "Test"
        cmd.find_document_by_filename = MagicMock(return_value=mock_doc)
        rich_text = MagicMock(spec=RichText)
        rich_text.source = '<a href="/docs/test.pdf">PDF</a>'
        rich_text.__class__ = RichText
        result = cmd.process_list_block([rich_text])
        assert result == 1

    def test_struct_item_processed(self):
        cmd = self._make_cmd()
        struct = MagicMock()
        struct.items = lambda: [("title", "hello")]
        result = cmd.process_list_block([struct])
        assert result == 0


class TestProcessStructBlockExtra:
    def _make_cmd(self):
        cmd = Command.__new__(Command)
        cmd.Document = MagicMock()
        cmd.page_replacements = []
        cmd.dry_run = False
        cmd.verbose = False
        cmd.stdout = StringIO()
        cmd.style = MagicMock()
        cmd.style.SUCCESS = lambda s: s
        return cmd

    def test_nested_dict_value_processed(self):
        cmd = self._make_cmd()
        struct = {"outer": {"inner": "text"}}
        result = cmd.process_struct_block(struct)
        assert result == 0

    def test_nested_list_value_processed(self):
        cmd = self._make_cmd()
        struct = {"items": ["text1", "text2"]}
        result = cmd.process_struct_block(struct)
        assert result == 0

    def test_richtext_value_replaced(self):
        from wagtail.rich_text import RichText

        cmd = self._make_cmd()
        mock_doc = MagicMock()
        mock_doc.id = 20
        mock_doc.title = "Doc"
        cmd.find_document_by_filename = MagicMock(return_value=mock_doc)
        rich_text = RichText('<a href="/docs/test.pdf">PDF</a>')
        struct = {"content": rich_text}
        result = cmd.process_struct_block(struct)
        assert result == 1


class TestHandleCommand:
    def _make_cmd(self):
        cmd = Command.__new__(Command)
        cmd.Document = MagicMock()
        cmd.processed_pages = 0
        cmd.total_replacements = 0
        cmd.page_replacements = []
        cmd.stdout = StringIO()
        cmd.stderr = StringIO()
        cmd.style = MagicMock()
        cmd.style.SUCCESS = lambda s: s
        cmd.style.WARNING = lambda s: s
        cmd.style.ERROR = lambda s: s
        return cmd

    def test_handle_dry_run_flag_set(self):
        cmd = self._make_cmd()
        with patch.object(cmd, "process_all_pages"):
            cmd.handle(dry_run=True, verbose=False, page_id=None)
            assert cmd.dry_run is True

    def test_handle_processes_all_pages_by_default(self):
        cmd = self._make_cmd()
        with patch.object(cmd, "process_all_pages") as mock_all:
            cmd.handle(dry_run=False, verbose=False, page_id=None)
            mock_all.assert_called_once()

    def test_handle_processes_specific_page_by_id(self):
        cmd = self._make_cmd()
        mock_page = MagicMock()
        mock_page.specific = mock_page
        with patch(
            "home.management.commands.fix_inline_pdf_links.Page"
        ) as mock_page_cls:
            mock_page_cls.objects.get.return_value = mock_page
            with patch.object(cmd, "process_single_page") as mock_single:
                cmd.handle(dry_run=False, verbose=False, page_id=42)
                mock_single.assert_called_once()

    def test_handle_handles_page_not_found(self):
        cmd = self._make_cmd()
        from wagtail.models import Page

        with patch.object(Page.objects, "get", side_effect=Page.DoesNotExist):
            cmd.handle(dry_run=False, verbose=False, page_id=999)
            # Should write error and return without crashing

    def test_handle_does_not_warn_when_replacements_are_found(self):
        cmd = self._make_cmd()

        def process_pages():
            cmd.processed_pages = 1
            cmd.total_replacements = 1

        with patch.object(cmd, "process_all_pages", side_effect=process_pages):
            cmd.handle(dry_run=False, verbose=True, page_id=None)

        assert "Processing complete." in cmd.stdout.getvalue()
        assert "No PDF links found." not in cmd.stdout.getvalue()


class TestFindDocumentByFilename:
    def _make_cmd(self):
        cmd = Command.__new__(Command)
        cmd.Document = MagicMock()
        cmd.page_replacements = []
        cmd.dry_run = False
        cmd.verbose = False
        cmd.stdout = StringIO()
        cmd.style = MagicMock()
        return cmd

    def test_returns_document_on_exact_match(self):
        cmd = self._make_cmd()
        mock_doc = MagicMock()
        cmd.Document.objects.filter.return_value.first.return_value = mock_doc
        result = cmd.find_document_by_filename("test.pdf")
        assert result is mock_doc

    def test_falls_back_to_base_name_when_no_exact_match(self):
        cmd = self._make_cmd()
        mock_doc = MagicMock()
        # First call returns None, second returns mock_doc
        cmd.Document.objects.filter.return_value.first.side_effect = [None, mock_doc]
        result = cmd.find_document_by_filename("test.pdf")
        assert result is mock_doc

    def test_returns_none_on_exception(self):
        cmd = self._make_cmd()
        cmd.Document.objects.filter.side_effect = Exception("DB error")
        result = cmd.find_document_by_filename("test.pdf")
        assert result is None


class TestProcessSinglePage:
    def _make_cmd(self):
        cmd = Command.__new__(Command)
        cmd.Document = MagicMock()
        cmd.processed_pages = 0
        cmd.total_replacements = 0
        cmd.page_replacements = []
        cmd.dry_run = False
        cmd.verbose = False
        cmd.stdout = StringIO()
        cmd.style = MagicMock()
        cmd.style.SUCCESS = lambda s: s
        cmd.style.WARNING = lambda s: s
        return cmd

    def test_process_page_without_body_no_crash(self):
        cmd = self._make_cmd()
        page = MagicMock()
        page.title = "Test Page"
        page.id = 1
        page.slug = "test"
        del page.body  # page has no body
        page._meta.get_fields.return_value = []
        cmd.process_single_page(page)
        # No crash, no replacements
        assert cmd.processed_pages == 0

    def test_process_page_with_body_calls_process_streamfield(self):
        cmd = self._make_cmd()
        page = MagicMock()
        page.title = "Test"
        page.id = 1
        page.slug = "test"
        page.body = [MagicMock()]
        page._meta.get_fields.return_value = []
        with patch.object(cmd, "process_streamfield", return_value=(page.body, 0)):
            cmd.process_single_page(page)

    def test_process_page_saves_when_replacements_made(self):
        cmd = self._make_cmd()
        page = MagicMock()
        page.title = "Test"
        page.id = 1
        page.slug = "test"
        page.body = [MagicMock()]
        page._meta.get_fields.return_value = []
        cmd.page_replacements = [("file.pdf", "Doc", 1)]
        with patch.object(cmd, "process_streamfield", return_value=(page.body, 1)):
            with patch("home.management.commands.fix_inline_pdf_links.transaction"):
                cmd.process_single_page(page)
                page.save.assert_called_once()


class TestCommandSetupAndPageProcessing:
    def test_command_initializes_state_and_registers_arguments(self):
        document_model = MagicMock()
        with patch(
            "home.management.commands.fix_inline_pdf_links.get_document_model",
            return_value=document_model,
        ):
            cmd = Command()

        assert cmd.Document is document_model
        assert cmd.processed_pages == 0
        assert cmd.total_replacements == 0
        assert cmd.page_replacements == []

        parser = MagicMock()
        cmd.add_arguments(parser)
        assert parser.add_argument.call_count == 3

    def test_process_all_pages_processes_live_specific_pages(self):
        cmd = TestProcessSinglePage()._make_cmd()
        pages = [MagicMock(), MagicMock()]
        with (
            patch(
                "home.management.commands.fix_inline_pdf_links.Page.objects.live"
            ) as live_pages,
            patch.object(cmd, "process_single_page") as process_single_page,
        ):
            live_pages.return_value.specific.return_value = pages
            cmd.process_all_pages()

        process_single_page.assert_has_calls([((pages[0],),), ((pages[1],),)])

    def test_process_single_page_processes_fields_in_verbose_mode_and_respects_dry_run(
        self,
    ):
        cmd = TestProcessSinglePage()._make_cmd()
        cmd.verbose = True
        page = SimpleNamespace(
            title="Test",
            id=3,
            slug="test",
            body=[SimpleNamespace(block_type="paragraph", value="old")],
            html_content='<a href="/docs/test.pdf">PDF</a>',
            path='<a href="/docs/path.pdf">excluded</a>',
            not_editable='<a href="/docs/ignored.pdf">ignored</a>',
            unmatched_html='<a href="/docs/unmatched.pdf">unmatched</a>',
            _meta=SimpleNamespace(
                get_fields=lambda: [
                    SimpleNamespace(name="not_editable", editable=False),
                    SimpleNamespace(name="path", editable=True),
                    SimpleNamespace(name="body", editable=True),
                    SimpleNamespace(name="html_content", editable=True),
                    SimpleNamespace(name="unmatched_html", editable=True),
                    SimpleNamespace(name="other", editable=True),
                ]
            ),
            save=MagicMock(),
        )
        cmd.page_replacements = []

        def process_streamfield(body):
            cmd.page_replacements.append(("body.pdf", "Body PDF", 11))
            return ["updated"], 1

        with (
            patch.object(
                cmd, "process_streamfield", side_effect=process_streamfield
            ) as process_streamfield,
            patch.object(
                cmd,
                "process_html_content",
                side_effect=lambda content: (
                    (content.replace("PDF", "document"), 1)
                    if "test.pdf" in content
                    else (content, 0)
                ),
            ) as process_html_content,
            patch(
                "home.management.commands.fix_inline_pdf_links.transaction.atomic"
            ) as atomic,
        ):
            cmd.process_single_page(page)

        assert process_streamfield.called
        assert process_html_content.call_count == 2
        assert page.body == ["updated"]
        assert page.html_content == '<a href="/docs/test.pdf">document</a>'
        assert page.path == '<a href="/docs/path.pdf">excluded</a>'
        assert page.unmatched_html == '<a href="/docs/unmatched.pdf">unmatched</a>'
        page.save.assert_called_once()
        atomic.assert_called_once()
        assert cmd.processed_pages == 1
        assert cmd.total_replacements == 1
        assert "Page type: SimpleNamespace" in cmd.stdout.getvalue()
        assert "Body length: 1" in cmd.stdout.getvalue()

        dry_run_cmd = TestProcessSinglePage()._make_cmd()
        dry_run_cmd.dry_run = True
        dry_run_cmd.page_replacements = [("test.pdf", "Test PDF", 12)]
        dry_run_page = SimpleNamespace(
            title="Test",
            id=4,
            slug="test",
            body=[SimpleNamespace(block_type="paragraph", value="old")],
            _meta=SimpleNamespace(get_fields=lambda: []),
            save=MagicMock(),
        )
        with patch.object(
            dry_run_cmd, "process_streamfield", return_value=(["updated"], 1)
        ):
            dry_run_cmd.process_single_page(dry_run_page)
        dry_run_page.save.assert_not_called()

        verbose_no_body_cmd = TestProcessSinglePage()._make_cmd()
        verbose_no_body_cmd.verbose = True
        verbose_no_body_page = SimpleNamespace(
            title="No Body",
            id=5,
            slug="no-body",
            _meta=SimpleNamespace(get_fields=lambda: []),
        )
        verbose_no_body_cmd.process_single_page(verbose_no_body_page)
        assert "Page type: SimpleNamespace" in verbose_no_body_cmd.stdout.getvalue()
        assert "Body length:" not in verbose_no_body_cmd.stdout.getvalue()


class TestProcessStreamfield:
    def _make_cmd(self):
        return TestProcessHtmlContent()._make_cmd()

    def test_processes_rich_text_struct_list_and_string_values(self):
        from wagtail.rich_text import RichText

        cmd = self._make_cmd()
        cmd.verbose = True
        document = SimpleNamespace(id=7, title="Found")
        cmd.find_document_by_filename = MagicMock(return_value=document)
        rich_text_block = SimpleNamespace(
            block_type="rich_text",
            value=RichText('<a href="/docs/rich.pdf">Rich</a>'),
        )
        struct_block = SimpleNamespace(
            block_type="struct",
            value={"content": '<a href="/docs/struct.pdf">Struct</a>'},
        )
        list_block = SimpleNamespace(
            block_type="list",
            value=['<a href="/docs/list.pdf">List</a>'],
        )
        string_block = SimpleNamespace(
            block_type="string",
            value='<a href="/docs/string.pdf">String</a>',
        )
        plain_string_block = SimpleNamespace(
            block_type="plain_string", value="No PDF link"
        )
        ignored_block = SimpleNamespace(block_type="ignored", value=42)
        streamfield = [
            rich_text_block,
            struct_block,
            list_block,
            string_block,
            plain_string_block,
            ignored_block,
        ]

        result, replacements = cmd.process_streamfield(streamfield)

        assert result is streamfield
        assert replacements == 4
        assert 'linktype="document"' in rich_text_block.value.source
        assert 'linktype="document"' in struct_block.value["content"]
        assert 'linktype="document"' in list_block.value[0]
        assert 'linktype="document"' in string_block.value
        assert "Block 0: rich_text" in cmd.stdout.getvalue()

    def test_process_streamfield_skips_blocks_without_values(self):
        cmd = self._make_cmd()
        block = SimpleNamespace(block_type="missing")

        result, replacements = cmd.process_streamfield([block])

        assert result == [block]
        assert replacements == 0

    def test_does_not_replace_unmatched_rich_text_or_struct_values(self):
        from wagtail.rich_text import RichText

        cmd = self._make_cmd()
        rich_text_block = SimpleNamespace(
            block_type="rich_text", value=RichText("<p>No link</p>")
        )
        struct_block = SimpleNamespace(
            block_type="struct", value={"content": "<p>No link</p>"}
        )

        result, replacements = cmd.process_streamfield([rich_text_block, struct_block])

        assert result[0].value.source == "<p>No link</p>"
        assert result[1].value["content"] == "<p>No link</p>"
        assert replacements == 0


class TestNestedBlockBranches:
    def _make_cmd(self):
        return TestProcessHtmlContent()._make_cmd()

    def test_struct_block_replaces_richtextblock_source_and_ignores_other_values(self):
        class RichTextBlockValue:
            def __init__(self, source):
                self.source = source

        cmd = self._make_cmd()
        cmd.find_document_by_filename = MagicMock(
            return_value=SimpleNamespace(id=11, title="Found")
        )
        struct = {
            "rich_block": RichTextBlockValue('<a href="/docs/struct.pdf">Struct</a>'),
            "unchanged_rich_block": RichTextBlockValue("<p>No link</p>"),
            "plain_text": "No link",
            "number": 123,
            "nested_dict": {"text": '<a href="/docs/nested.pdf">Nested</a>'},
            "nested_list": ["<p>Plain list item</p>"],
        }

        replacements = cmd.process_struct_block(struct)

        assert replacements == 2
        assert 'linktype="document"' in struct["rich_block"].source
        assert struct["unchanged_rich_block"].source == "<p>No link</p>"
        assert 'linktype="document"' in struct["nested_dict"]["text"]
        assert struct["plain_text"] == "No link"

    def test_list_block_processes_richtext_source_and_ignores_other_objects(self):
        class RichTextBlockValue:
            def __init__(self, source):
                self.source = source

        cmd = self._make_cmd()
        cmd.find_document_by_filename = MagicMock(
            return_value=SimpleNamespace(id=13, title="Found")
        )
        values = [
            RichTextBlockValue('<a href="/docs/list.pdf">List</a>'),
            object(),
            "plain text",
        ]

        replacements = cmd.process_list_block(values)

        assert replacements == 1
        assert 'linktype="document"' in values[0].source

    def test_struct_block_richtext_value_without_source_attribute(self):
        class FakeRichText:
            def __init__(self, content):
                self.content = content

            def __str__(self):
                return self.content

        cmd = self._make_cmd()
        cmd.find_document_by_filename = MagicMock(
            return_value=SimpleNamespace(id=14, title="Found")
        )
        struct = {
            "rich_text": FakeRichText('<a href="/docs/rich.pdf">Rich</a>'),
            "unchanged_rich_text": FakeRichText("<p>No link</p>"),
        }

        with patch(
            "home.management.commands.fix_inline_pdf_links.RichText", FakeRichText
        ):
            replacements = cmd.process_struct_block(struct)

        assert replacements == 1
        assert 'linktype="document"' in struct["rich_text"].content
        assert struct["unchanged_rich_text"].content == "<p>No link</p>"

    def test_dict_fallback_branches_when_items_attribute_is_unavailable(self):
        class DictWithoutItems(dict):
            @property
            def items(self):
                raise AttributeError

        cmd = self._make_cmd()
        value = DictWithoutItems()
        cmd.process_struct_block = MagicMock(return_value=1)
        block = SimpleNamespace(block_type="dict", value=value)

        _, streamfield_replacements = cmd.process_streamfield([block])
        list_replacements = cmd.process_list_block([value])

        assert streamfield_replacements == 1
        assert list_replacements == 1
        assert cmd.process_struct_block.call_count == 2
