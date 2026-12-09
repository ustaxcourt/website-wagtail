"""Tests for home/utils/anchors.py."""

import pytest
from wagtail.models import Locale, Page

from home.models import EnhancedStandardPage
from home.utils.anchors import normalize_anchor, page_anchor_ids

pytestmark = pytest.mark.django_db


def make_page(anchors=("first",), paragraph=""):
    """A published page with one Q&A per anchor, plus an optional paragraph."""
    body = [
        (
            "questionanswers",
            {
                "display_filter_section": False,
                "questions": [
                    {
                        "question": f"Question {anchor}?",
                        "answer": "<p>Answer</p>",
                        "anchortag": anchor,
                        "filtertag": "",
                    }
                    for anchor in anchors
                ],
            },
        )
    ]
    if paragraph:
        body.append(("paragraph", paragraph))
    page = EnhancedStandardPage(title="FAQs", slug="faqs", body=body)
    Locale.objects.get_or_create(language_code="en")
    root = Page.get_first_root_node() or Page.add_root(title="Root", slug="root")
    root.add_child(instance=page)
    return page


class TestNormalizeAnchor:
    @pytest.mark.parametrize(
        "value, expected",
        [
            ("faq-1", "faq-1"),
            ("#faq-1", "faq-1"),
            ("  #faq-1  ", "faq-1"),
            ("# faq-1", "faq-1"),
            (None, ""),
        ],
    )
    def test_strips_spaces_and_leading_hash(self, value, expected):
        assert normalize_anchor(value) == expected


class TestPageAnchorIds:
    def test_finds_question_anchortags(self):
        page = make_page(anchors=("first", "second"))
        assert page_anchor_ids(page) == {"first", "second"}

    def test_finds_id_attributes_in_html_content(self):
        page = make_page(paragraph='<p id="in-paragraph">Text</p>')
        assert "in-paragraph" in page_anchor_ids(page)

    def test_accepts_a_generic_page_instance(self):
        page = make_page()
        assert page_anchor_ids(Page.objects.get(pk=page.pk)) == {"first"}
