"""Tests for home/models/snippets/anchor_alias.py."""

import pytest
from django.core.exceptions import ValidationError
from wagtail.models import Locale, Page

from home.models import AnchorAlias, EnhancedStandardPage
from home.models.snippets.anchor_alias import normalize_anchor, page_anchor_ids

pytestmark = pytest.mark.django_db


def make_page(slug="faqs", anchors=("current-anchor",), paragraph=""):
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
    page = EnhancedStandardPage(title=slug.title(), slug=slug, body=body)
    Locale.objects.get_or_create(language_code="en")
    root = Page.get_first_root_node() or Page.add_root(title="Root", slug="root")
    root.add_child(instance=page)
    return page


def make_alias(page, old="old-anchor", new="current-anchor", **kwargs):
    alias = AnchorAlias(page=page, old_anchor=old, new_anchor=new, **kwargs)
    alias.full_clean()
    alias.save()
    return alias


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
        assert page_anchor_ids(Page.objects.get(pk=page.pk)) == {"current-anchor"}


class TestValidation:
    def test_valid_alias_saves(self):
        alias = make_alias(make_page())
        assert AnchorAlias.objects.get(pk=alias.pk).old_anchor == "old-anchor"

    def test_leading_hash_is_removed_before_saving(self):
        alias = make_alias(make_page(), old="#old-anchor", new=" #current-anchor ")
        assert (alias.old_anchor, alias.new_anchor) == ("old-anchor", "current-anchor")

    @pytest.mark.parametrize("field", ["old_anchor", "new_anchor"])
    def test_spaces_inside_an_anchor_are_rejected(self, field):
        values = {"old_anchor": "old-anchor", "new_anchor": "current-anchor"}
        values[field] = "has space"
        alias = AnchorAlias(page=make_page(), **values)
        with pytest.raises(ValidationError) as exc:
            alias.full_clean()
        assert field in exc.value.message_dict

    def test_old_and_new_must_differ(self):
        alias = AnchorAlias(page=make_page(), old_anchor="same", new_anchor="#same")
        with pytest.raises(ValidationError) as exc:
            alias.full_clean()
        assert "must be different" in exc.value.message_dict["new_anchor"][0]

    def test_old_anchor_that_still_exists_on_the_page_is_rejected(self):
        """The real anchor would always win, so the alias would never be used."""
        page = make_page(anchors=("current-anchor", "still-here"))
        alias = AnchorAlias(
            page=page, old_anchor="still-here", new_anchor="current-anchor"
        )
        with pytest.raises(ValidationError) as exc:
            alias.full_clean()
        assert "still exists on the page" in exc.value.message_dict["old_anchor"][0]

    def test_duplicate_old_anchor_on_same_page_is_rejected(self):
        page = make_page()
        make_alias(page)
        duplicate = AnchorAlias(page=page, old_anchor="old-anchor", new_anchor="other")
        with pytest.raises(ValidationError) as exc:
            duplicate.full_clean()
        assert "already has an alias" in str(exc.value)

    def test_same_old_anchor_on_different_pages_is_allowed(self):
        make_alias(make_page(slug="first"))
        make_alias(make_page(slug="second"))
        assert AnchorAlias.objects.filter(old_anchor="old-anchor").count() == 2

    def test_new_anchor_missing_from_page_is_allowed(self):
        """The target may only exist in a draft that's about to be published."""
        alias = make_alias(make_page(), new="not-published-yet")
        assert alias.pk


class TestNewAnchorOnPage:
    def test_reports_yes_when_target_exists(self):
        assert make_alias(make_page()).new_anchor_on_page() == "Yes"

    def test_reports_not_found_when_target_is_missing(self):
        """E.g. the question was renamed or deleted after the alias was made."""
        alias = make_alias(make_page(), new="renamed-later")
        assert alias.new_anchor_on_page() == "Not found"


def test_deleting_the_page_deletes_its_aliases():
    page = make_page()
    make_alias(page)
    page.delete()
    assert not AnchorAlias.objects.exists()


def test_str_shows_old_and_new_anchor():
    assert str(AnchorAlias(old_anchor="a", new_anchor="b")) == "#a → #b"
