from django.core.exceptions import ValidationError
from django.db import models
from modelcluster.fields import ParentalKey
from modelcluster.models import ClusterableModel
from wagtail import blocks
from wagtail.models import Orderable, Page
from wagtail.fields import RichTextField, StreamField
from home.blocks import QuickAccessTilesBlock
from home.models.pages.enhanced_standard import EnhancedStandardPage
from wagtail.admin.panels import FieldPanel, InlinePanel
from wagtail.search import index
from home.models.config import IconCategories
from home.models.custom_blocks.button import SideCardLinkBlock
from home.models.custom_blocks.common import custom_promote_panels
from home.models.custom_blocks.page_selector import PageSelectorBlock
from home.admin.moderation import ModerationTabbedInterface
from home.forms import ReviewByRequiredOnSubmitForm
from home.models.snippets.call_to_action import CallToActionBox


class SideCard(Orderable, ClusterableModel):
    page = ParentalKey(
        "PetitionerExperiencePage", related_name="side_cards", on_delete=models.CASCADE
    )
    icon = models.CharField(
        max_length=200,
        choices=IconCategories.choices,
        blank=True,
        default="",
        help_text="Optional icon for this side card.",
    )
    header_title = models.CharField(max_length=255)
    # Optional: e.g. a plain_links card may be just a header and links.
    introductory_text = RichTextField(blank=True)
    color = models.CharField(
        max_length=20,
        # TODO: we gotta get this list of colors from a central place
        choices=[
            ("white", "White"),
            ("gray", "Gray"),
            ("dark-primary", "Dark-Primary"),
            ("green", "Green"),
            ("yellow", "Yellow"),
            ("blue", "Blue"),
            ("navy", "Navy"),
        ],
        default="white",
    )
    # TODO: one style applies to every link on the card. Move this per-link
    # if a card ever needs to mix styles (e.g. a contact row and a plain link).
    link_display_style = models.CharField(
        max_length=20,
        choices=[
            ("contact", "Contact rows (icon + text in a white pill)"),
            ("button", "Full-width button(s)"),
            ("plain_links", "Plain underlined text links"),
            ("card", "Whole card is one link (icon + header title)"),
        ],
        default="button",
        help_text="How the links below should be displayed on this card.",
    )
    links = StreamField(
        [("side_card_link", SideCardLinkBlock())],
        blank=True,
        use_json_field=True,
        help_text="Informational blocks/buttons for this side card.",
    )

    panels = [
        FieldPanel("icon"),
        FieldPanel("header_title"),
        FieldPanel("introductory_text"),
        FieldPanel("color"),
        FieldPanel("link_display_style"),
        FieldPanel("links"),
    ]

    def __str__(self):
        return self.header_title


class PetitionerExperiencePage(EnhancedStandardPage):
    template = "home/petitioner_experience_page.html"
    base_form_class = ReviewByRequiredOnSubmitForm
    # Read by callout_block.html so these pages' callouts are announced as notes,
    # the same way as the e-file guide's warning banner.
    uses_note_callouts = True

    class Meta:
        verbose_name = "Petitioner Experience Page"

    introductory_text = RichTextField(
        help_text="Text to be displayed at the top of the page under the page's title.",
        blank=True,
    )

    show_dawson_logo = models.BooleanField(
        default=False,
        help_text="Check to display the DAWSON logo to the left of the page's title and introductory text.",
        verbose_name="Show DAWSON Logo",
    )

    breadcrumb = StreamField(
        [
            (
                "breadcrumb",
                blocks.StructBlock(
                    [
                        (
                            "breadcrumb_title",
                            blocks.CharBlock(label="Breadcrumb Title"),
                        ),
                        (
                            "breadcrumb_page",
                            PageSelectorBlock(
                                label="Breadcrumb Page", required=False, max_num=1
                            ),
                        ),
                    ],
                    label="Page Breadcrumb",
                    required=False,
                ),
            ),
        ],
        blank=True,
        max_num=1,
        use_json_field=True,
    )

    resource_cards = StreamField(
        [("quick_access_tiles", QuickAccessTilesBlock(label="Resource Cards"))],
        blank=True,
        max_num=1,
        use_json_field=True,
    )

    call_to_action = models.ForeignKey(
        CallToActionBox,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    content_panels = Page.content_panels + [
        FieldPanel("show_floating_definitions_button"),
        FieldPanel("navigation_ribbon"),
        FieldPanel("breadcrumb"),
        FieldPanel("show_dawson_logo"),
        FieldPanel("introductory_text"),
        FieldPanel("body"),
        FieldPanel("resource_cards"),
        FieldPanel("call_to_action"),
        InlinePanel("side_cards", label="Side Cards"),
    ]

    edit_handler = ModerationTabbedInterface.create_for_page(
        content_panels=content_panels, promote_panels=custom_promote_panels
    )

    search_fields = EnhancedStandardPage.search_fields + [
        index.SearchField("introductory_text"),
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # EnhancedStandardPage leaves the floating Definitions button off, and a
        # child model can't change a parent's field default, so turn it on here
        # for new Petitioner Experience pages (editors' "add page" form and
        # initializers). Pages loaded from the database are positional-arg
        # instances and keep their saved value, as does an explicit kwarg.
        if (
            self._state.adding
            and not args
            and "show_floating_definitions_button" not in kwargs
        ):
            self.show_floating_definitions_button = True

    def clean(self):
        super().clean()
        breadcrumb = self.breadcrumb[0] if self.breadcrumb else None
        if breadcrumb:
            has_title = bool(breadcrumb.value.get("breadcrumb_title"))
            has_page = bool(breadcrumb.value.get("breadcrumb_page"))
            if has_page and not has_title:
                raise ValidationError(
                    {
                        "breadcrumb": "A Breadcrumb Title must be provided when Breadcrumb Page is provided."
                    }
                )
            if has_title and not has_page:
                raise ValidationError(
                    {
                        "breadcrumb": "A Breadcrumb Page must be provided when Breadcrumb Title is provided."
                    }
                )

    @property
    def has_resource_tiles(self):
        # An empty Resource Cards block is still a truthy StreamField.
        return any(block.value["tiles"] for block in self.resource_cards)

    @property
    def breadcrumb_title(self):
        breadcrumb = self.breadcrumb[0] if self.breadcrumb else None
        return breadcrumb.value.get("breadcrumb_title") if breadcrumb else ""

    @property
    def breadcrumb_page_url(self):
        breadcrumb = self.breadcrumb[0] if self.breadcrumb else None
        if not breadcrumb:
            return ""

        page_selection = breadcrumb.value.get("breadcrumb_page")
        if not page_selection:
            return ""

        selected_page = page_selection[0]
        if selected_page.block_type == "internal_page":
            return selected_page.value.url
        return selected_page.value
