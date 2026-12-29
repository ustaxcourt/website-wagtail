from functools import cached_property

from wagtail import blocks
from home.models.custom_blocks.link import LinkBlock

from home.models.snippets.faq_filter_tag import (
    FAQFilterTag,
    get_faq_filter_tag_choices,
)


class QuestionAnswerBlock(blocks.StructBlock):
    question = blocks.CharBlock(required=False)
    answer = blocks.RichTextBlock()
    anchortag = blocks.CharBlock()
    filtertag = blocks.ChoiceBlock(
        choices=get_faq_filter_tag_choices,
        required=True,
        label="FilterTag",
    )
    helpful_resources = blocks.ListBlock(
        LinkBlock(), label="Helpful Resources", default=[]
    )

    class Meta:
        label = "Q&A"


class QuestionAnswersValue(blocks.StructValue):
    """
    Resolves the FilterTag slugs stored on each question to display names.

    Only relies on each question having a ``filtertag`` slug, so other Q&A blocks
    (e.g. the raw HTML page's) can reuse it with a different question shape.
    """

    @cached_property
    def _tag_names(self):
        slugs = {qa.get("filtertag") for qa in self["questions"]}
        return dict(
            FAQFilterTag.objects.filter(slug__in=slugs).values_list("slug", "name")
        )

    def tag_name(self, slug):
        return self._tag_names.get(slug, "")

    @property
    def filter_tags(self):
        """
        Distinct (slug, name) pairs for the filter buttons.

        Tags listed in ``filter_order`` come first, in that order. Any other tag
        follows in the order it first appears on the questions.
        """
        seen = {}
        for slug in self.get("filter_order") or []:
            if slug in self._tag_names and slug not in seen:
                seen[slug] = self._tag_names[slug]
        for qa in self["questions"]:
            slug = qa.get("filtertag")
            if slug in self._tag_names and slug not in seen:
                seen[slug] = self._tag_names[slug]
        return list(seen.items())

    @property
    def entries(self):
        """Each question paired with its FilterTag's display name."""
        return [(qa, self.tag_name(qa.get("filtertag"))) for qa in self["questions"]]


class QuestionAnswersBlock(blocks.StructBlock):
    display_filter_section = blocks.BooleanBlock(
        required=False,
        default=False,
        label="Display Filter Section",
        help_text="Show FilterTag buttons above the questions and display each question as an accordion.",
    )
    filter_order = blocks.ListBlock(
        blocks.ChoiceBlock(choices=get_faq_filter_tag_choices),
        required=False,
        default=[],
        label="Filter button order",
        help_text="Optional. List FilterTags in the order their buttons should appear. Tags left out follow in the order they first appear on the questions.",
    )
    questions = blocks.ListBlock(
        QuestionAnswerBlock(),
        label="Questions",
        help_text="Add a question and answer. Link the anchor tag number. Select the FAQ FilterTag type in the dropdown.",
    )

    class Meta:
        label = "Question and Answer"
        value_class = QuestionAnswersValue
