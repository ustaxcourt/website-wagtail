from urllib.parse import urlsplit

from django.core.exceptions import ValidationError
from django.db import models
from wagtail import blocks
from wagtail.admin.panels import FieldPanel
from wagtail.fields import StreamField
from wagtail.models import Page

from home.admin.moderation import ModerationTabbedInterface
from home.mixins.moderation import ModerationMixin
from home.models.custom_blocks.common import custom_promote_panels

URL_HELP_TEXT = (
    "A path on this site (for example /petitioners-help#FAQS24) "
    "or a full https:// address."
)


def normalize_fragment(value):
    """Fragments are matched without the leading # and ignoring case."""
    return (value or "").strip().lstrip("#").lower()


def validate_redirect_url(value):
    """Allow site paths and https URLs only, so javascript: and //host are rejected."""
    has_unsafe_characters = "\\" in value or any(
        c.isspace() or not c.isprintable() for c in value
    )
    try:
        parts = urlsplit(value)
    except ValueError:
        parts = None

    is_site_path = value.startswith("/") and not value.startswith("//")
    is_https_url = bool(parts and parts.scheme == "https" and parts.netloc)

    if has_unsafe_characters or not (is_site_path or is_https_url):
        raise ValidationError(f"Enter a valid URL. {URL_HELP_TEXT}")


class FragmentRedirectBlock(blocks.StructBlock):
    fragment = blocks.CharBlock(
        help_text="The part of the old link after the #, for example FAQS6.",
    )
    url = blocks.CharBlock(label="Redirect URL", help_text=URL_HELP_TEXT)

    def clean(self, value):
        cleaned = super().clean(value)
        errors = {}
        if not normalize_fragment(cleaned["fragment"]):
            errors["fragment"] = ValidationError("Enter a fragment, such as FAQS6.")
        try:
            validate_redirect_url(cleaned["url"])
        except ValidationError as error:
            errors["url"] = error
        if errors:
            raise blocks.StructBlockValidationError(errors)
        return cleaned

    class Meta:
        icon = "redirect"


class FragmentRedirectPage(ModerationMixin, Page):
    """
    Redirects an old URL to a new one based on the fragment (#...) requested.

    Browsers never send the fragment to the server, so the redirect happens in
    the browser (see app/static/js/fragment-redirect.js).
    """

    default_redirect_url = models.CharField(
        "Default redirect URL",
        max_length=500,
        help_text=f"Used when no fragment matches. {URL_HELP_TEXT}",
    )

    redirects = StreamField(
        [("redirect", FragmentRedirectBlock())],
        blank=True,
        verbose_name="Fragment redirects",
    )

    content_panels = Page.content_panels + [
        FieldPanel("default_redirect_url"),
        FieldPanel("redirects"),
    ]

    edit_handler = ModerationTabbedInterface.create_for_page(
        content_panels=content_panels, promote_panels=custom_promote_panels
    )

    subpage_types = []

    class Meta:
        abstract = False

    def clean(self):
        super().clean()
        errors = {}

        if self.default_redirect_url:
            try:
                validate_redirect_url(self.default_redirect_url)
            except ValidationError as error:
                errors["default_redirect_url"] = error
            else:
                if self._is_own_url(self.default_redirect_url):
                    errors["default_redirect_url"] = ValidationError(
                        "A page cannot redirect to itself."
                    )

        seen = set()
        for block in self.redirects:
            fragment = normalize_fragment(block.value["fragment"])
            if fragment in seen:
                errors["redirects"] = ValidationError(
                    f'The fragment "{block.value["fragment"]}" is listed more than once.'
                )
            elif self._is_own_url(block.value["url"]):
                errors["redirects"] = ValidationError(
                    "A page cannot redirect to itself."
                )
            seen.add(fragment)

        if errors:
            raise ValidationError(errors)

    def _is_own_url(self, url):
        parts = urlsplit(url)
        if parts.scheme or parts.netloc:
            return False
        url_parts = self.get_url_parts() if self.pk else None
        own_path = url_parts[2] if url_parts and url_parts[2] else f"/{self.slug}"
        return parts.path.rstrip("/") == own_path.rstrip("/")

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["redirect_data"] = {
            "fallback": self.default_redirect_url,
            "map": {
                normalize_fragment(block.value["fragment"]): block.value["url"]
                for block in self.redirects
            },
        }
        return context

    def get_sitemap_urls(self, request=None):
        return []
