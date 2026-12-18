"""
Fragment redirects: send each ``/old-path#fragment`` link to its own new page.

A normal redirect can't do this. Browsers never send the ``#...`` part of a URL
to the server, so a server-side redirect sends every link to ``/old-path`` to
the same place.

Instead, when ``/old-path`` would otherwise 404, FragmentRedirectMiddleware
serves a small interstitial page there (templates/fragment_redirect.html). Its
script reads the fragment in the browser and replaces the location with the
matching rule's target (a page on this site, or any external URL), or with
the fallback when the fragment is empty or unknown. Without JavaScript the page
stays put and lists where each fragment goes, because the server can't tell
which one the visitor wanted.

Redirects are kept in one central list (a snippet) rather than on pages, so
they're easy to review and delete once old links no longer matter.
"""

from urllib.parse import urlparse

from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import models
from modelcluster.fields import ParentalKey
from modelcluster.models import ClusterableModel
from wagtail.admin.forms import WagtailAdminModelForm
from wagtail.admin.panels import FieldPanel, InlinePanel
from wagtail.contrib.redirects.models import Redirect
from wagtail.models import Orderable, Page, Site
from wagtail.snippets.models import register_snippet
from wagtail.snippets.views.snippets import SnippetViewSet

from home.utils.anchors import INVALID_ANCHOR_CHARS, normalize_anchor, page_anchor_ids

ANCHOR_MISSING = "anchor_missing"
_INVALID_ANCHOR_MESSAGE = 'Anchors can\'t contain spaces or "#".'


def normalize_old_path(value):
    """
    Normalize a path the way Wagtail's Redirect does, minus any query string.

    "/dawson-faqs-basics/", "dawson-faqs-basics" and
    "https://example.gov/dawson-faqs-basics/?x=1" all become "/dawson-faqs-basics".
    """
    value = (value or "").strip()
    if not value:
        return ""
    return urlparse(Redirect.normalise_path(value)).path


def _page_url(page, anchor, request=None):
    """A page's URL plus an optional "#anchor", or None if the page is missing."""
    if page is None:
        return None
    url = page.get_url(request)
    if not url:
        return None
    return f"{url}#{anchor}" if anchor else url


def _validate_anchor(page, anchor, field):
    """Errors for an anchor that is malformed or isn't on the page's content."""
    if not anchor:
        return {}
    if INVALID_ANCHOR_CHARS.search(anchor):
        return {field: ValidationError(_INVALID_ANCHOR_MESSAGE)}
    if page is not None and anchor not in page_anchor_ids(page):
        return {
            field: ValidationError(
                f'"#{anchor}" isn\'t on "{page.title}". Check the spelling, or '
                "leave it blank to go to the top of the page.",
                code=ANCHOR_MISSING,
            )
        }
    return {}


def _target_problems(label, page, anchor):
    """List-view problems for one target: deleted, unpublished or missing anchor."""
    if page is None:
        return [f"{label}: page was deleted"]
    if not page.live:
        return [f'{label}: "{page.title}" isn\'t published']
    if anchor and anchor not in page_anchor_ids(page):
        return [f'{label}: "#{anchor}" isn\'t on "{page.title}"']
    return []


class FragmentRedirectForm(WagtailAdminModelForm):
    def clean(self):
        """
        Reject two rules for the same fragment, compared after normalizing.

        The inline formset's own uniqueness check compares the raw input, so
        "FAQS1" and "#FAQS1" would pass it and then fail the database constraint.
        Saved rules the editor didn't touch count too, since they stay in the
        database; only blank new rows and rules being deleted are left out.
        """
        cleaned_data = super().clean()
        rules = self.formsets.get("rules")
        if rules is None or not rules.is_valid():
            return cleaned_data
        seen = set()
        for form in rules.forms:
            is_blank_new_row = form.instance.pk is None and not form.has_changed()
            if is_blank_new_row or form.cleaned_data.get("DELETE"):
                continue
            fragment = form.instance.fragment
            if fragment in seen:
                form.add_error("fragment", "Another rule already uses this fragment.")
            seen.add(fragment)
        return cleaned_data


class FragmentRedirect(ClusterableModel):
    base_form_class = FragmentRedirectForm

    old_path = models.CharField(
        max_length=255,
        unique=True,
        verbose_name="Old path",
        help_text='The old URL\'s path, without the "#" part, e.g. /dawson-faqs-basics. '
        "This takes effect only once nothing else is published at this path.",
    )
    fallback_page = models.ForeignKey(
        "wagtailcore.Page",
        null=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Where to send visitors whose link has no fragment, or one with no "
        "rule below, and visitors without JavaScript.",
    )
    fallback_anchor = models.CharField(
        max_length=255,
        blank=True,
        help_text='Optional. An anchor on the fallback page, without the "#".',
    )
    note = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional. Why the redirect exists, to help decide later when it can be deleted.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    panels = [
        FieldPanel("old_path"),
        FieldPanel("fallback_page"),
        FieldPanel("fallback_anchor"),
        FieldPanel("note"),
        InlinePanel(
            "rules",
            label="Fragment rule",
            heading="Fragment rules",
            help_text="Send a link with this fragment somewhere other than the fallback.",
        ),
    ]

    class Meta:
        verbose_name = "Fragment redirect"
        verbose_name_plural = "Fragment redirects"
        ordering = ["old_path"]

    def __str__(self):
        return self.old_path

    def clean(self):
        super().clean()
        self.old_path = normalize_old_path(self.old_path)
        self.fallback_anchor = normalize_anchor(self.fallback_anchor)

        errors = {}
        if self.old_path == "/":
            errors["old_path"] = ValidationError("The home page can't be redirected.")
        elif (
            self.old_path
            and Redirect.objects.filter(old_path__iexact=self.old_path).exists()
        ):
            errors["old_path"] = ValidationError(
                "A redirect (Settings > Redirects) already uses this path. "
                "Delete it first, or use it instead of a fragment redirect."
            )
        errors.update(
            _validate_anchor(
                self.fallback_page, self.fallback_anchor, "fallback_anchor"
            )
        )
        if errors:
            raise ValidationError(errors)

    def fallback_url(self, request=None):
        return _page_url(self.fallback_page, self.fallback_anchor, request)

    def rule_urls(self, request=None):
        """Fragment -> target URL for every rule whose target page still exists."""
        urls = {}
        for rule in self.rules.all():
            url = rule.target_url(request)
            if url:
                urls[rule.fragment] = url
        return urls

    def rule_links(self, request=None):
        """Every rule whose target still exists, as fragment, URL and label."""
        links = []
        for rule in self.rules.all():
            url = rule.target_url(request)
            if url:
                links.append(
                    {
                        "fragment": rule.fragment,
                        "url": url,
                        "label": rule.target_label(),
                    }
                )
        return links

    def live_page_at_old_path(self):
        """The live page currently served at old_path on the default site, if any."""
        site = (
            Site.objects.filter(is_default_site=True)
            .select_related("root_page")
            .first()
        )
        if site is None or not self.old_path:
            return None
        url_path = site.root_page.url_path + self.old_path.strip("/") + "/"
        return Page.objects.live().filter(url_path=url_path).first()

    def problems(self):
        problems = _target_problems(
            "Fallback", self.fallback_page, self.fallback_anchor
        )
        for rule in self.rules.all():
            if not rule.external_url:
                problems += _target_problems(
                    f"#{rule.fragment}", rule.target_page, rule.target_anchor
                )
        return problems

    # List view columns

    def fallback(self):
        return self.fallback_url() or "Missing"

    def rule_count(self):
        return self.rules.count()

    rule_count.short_description = "Rules"  # type: ignore[attr-defined]

    def status(self):
        page = self.live_page_at_old_path()
        if page:
            return f'Waiting: "{page.title}" is still published here'
        return "Active"

    def problems_summary(self):
        return "; ".join(self.problems()) or "None"

    problems_summary.short_description = "Problems"  # type: ignore[attr-defined]


class FragmentRedirectRule(Orderable):
    redirect = ParentalKey(
        FragmentRedirect, on_delete=models.CASCADE, related_name="rules"
    )
    fragment = models.CharField(
        max_length=255,
        help_text='The fragment old links use, without the "#", e.g. FAQS2.',
    )
    target_page = models.ForeignKey(
        "wagtailcore.Page",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
        help_text="Where to send links with this fragment. Choose a page, or enter "
        "an external URL below.",
    )
    target_anchor = models.CharField(
        max_length=255,
        blank=True,
        help_text='Optional. An anchor on the target page, without the "#". '
        "FAQ questions open automatically.",
    )
    external_url = models.URLField(
        max_length=500,
        blank=True,
        validators=[URLValidator(schemes=["http", "https"])],
        verbose_name="External URL",
        help_text="Or send links with this fragment to another site, e.g. "
        "https://dawson.ustaxcourt.gov/todays-orders. Leave the page blank.",
    )

    panels = [
        FieldPanel("fragment"),
        FieldPanel("target_page"),
        FieldPanel("target_anchor"),
        FieldPanel("external_url"),
    ]

    class Meta(Orderable.Meta):
        verbose_name = "Fragment rule"
        verbose_name_plural = "Fragment rules"
        constraints = [
            models.UniqueConstraint(
                fields=["redirect", "fragment"],
                name="unique_fragment_per_fragment_redirect",
                violation_error_message="This redirect already has a rule for that fragment.",
            ),
        ]

    def __str__(self):
        return f"#{self.fragment} → {self.target_url() or 'missing page'}"

    def clean(self):
        super().clean()
        self.fragment = normalize_anchor(self.fragment)
        self.target_anchor = normalize_anchor(self.target_anchor)

        errors = {}
        if INVALID_ANCHOR_CHARS.search(self.fragment):
            errors["fragment"] = ValidationError(_INVALID_ANCHOR_MESSAGE)
        if self.external_url:
            if self.target_page_id:
                errors["external_url"] = ValidationError(
                    "Choose a page or enter an external URL, not both."
                )
            elif self.target_anchor:
                errors["target_anchor"] = ValidationError(
                    "Anchors only apply to pages. For an external URL, put the "
                    '"#..." at the end of the URL.'
                )
        elif not self.target_page_id:
            errors["target_page"] = ValidationError(
                "Choose a page or enter an external URL."
            )
        else:
            errors.update(
                _validate_anchor(self.target_page, self.target_anchor, "target_anchor")
            )
        if errors:
            raise ValidationError(errors)

    def target_label(self):
        """Link text for the target: the page's title, or the external URL."""
        if self.external_url:
            return self.external_url
        return self.target_page.title if self.target_page else ""

    def target_url(self, request=None):
        """The external URL if set, otherwise the target page's URL and anchor."""
        if self.external_url:
            return self.external_url
        return _page_url(self.target_page, self.target_anchor, request)


class FragmentRedirectViewSet(SnippetViewSet):
    model = FragmentRedirect
    icon = "redirect"
    menu_label = "Fragment redirects"
    list_display = [
        "old_path",
        "fallback",
        "rule_count",
        "status",
        "problems_summary",
        "note",
    ]
    ordering = ["old_path"]


register_snippet(FragmentRedirectViewSet)
