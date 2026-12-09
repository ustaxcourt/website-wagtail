"""
TEMPORARY: create fragment redirects for the old DAWSON FAQ pages, for testing.

The rules come from the product owner's suggested mappings for the petitioner
experience. Entries whose destination is a page on this site or an external URL
are created; documents and "No redirect" entries are listed as skipped and fall
through to the fallback. Fallbacks are placeholders (/dawson) until the product
owner picks one per page.

    python manage.py create_test_fragment_redirects                     # create or refresh
    python manage.py create_test_fragment_redirects --unpublish-old-pages
    python manage.py create_test_fragment_redirects --undo              # delete + republish

Redirects only take effect once nothing is published at the old path, hence
--unpublish-old-pages. Delete this command once real redirects are seeded.
"""

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from wagtail.models import Page, Site

from home.models import FragmentRedirect, FragmentRedirectRule
from home.models.snippets.fragment_redirect import ANCHOR_MISSING

NOTE = "TEMPORARY test data from the suggested DAWSON FAQ mappings"
PLACEHOLDER_FALLBACK = "/dawson"

# (old path, [(fragment, target path or external URL, target anchor)],
#  [(fragment, why skipped)])
REDIRECTS = [
    (
        "/dawson-faqs-basics",
        [
            ("FAQS1", "/dawson", ""),
            ("FAQS2", "/release-notes", ""),
            ("FAQS3", "/court-fees", ""),
            ("FAQS4", "/dawson", ""),
            ("FAQS5", "https://status.ustaxcourt.gov", ""),
            ("FAQS6", "/dawson", ""),
            ("FAQS7", "/dawson", ""),
        ],
        [],
    ),
    (
        "/dawson-faqs-account-management",
        [
            ("FAQS1", "/dawson", ""),
            ("FAQS2", "/dawson", ""),
            ("FAQS3", "/dawson", ""),
            ("FAQS6", "https://app.dawson.ustaxcourt.gov/forgot-password", ""),
            ("FAQS7", "/dawson-how-to-update-contact-info", ""),
        ],
        [
            ("FAQS4", "No redirect"),
            ("FAQS5", "No redirect"),
            ("FAQS8", "No redirect"),
            ("FAQS9", "No redirect"),
        ],
    ),
    (
        "/dawson-faqs-case-management",
        [
            ("FAQS1", "/petitioners-help", "FAQ2"),
            ("FAQS2", "/dawson-how-to-pay-filing-fee", ""),
            ("FAQS6", "/dawson-troubleshoot-file-uploads", ""),
            ("FAQS7", "/dawson-troubleshoot-file-uploads", ""),
        ],
        [
            ("FAQS3", "No redirect"),
            ("FAQS4", "document: efiling_in_consolidated_cases.mp4"),
            ("FAQS5", "document: rule-21.pdf"),
        ],
    ),
    (
        "/dawson-faqs-training-and-support",
        [
            ("FAQS1", "/dawson-user-guides", ""),
            ("FAQS2", "/petitioners-help", "FAQ14"),
        ],
        [],
    ),
    (
        "/dawson-faqs-searches-public-access",
        [
            ("START1", "/dawson-user-guides", ""),
            ("START2", "https://dawson.ustaxcourt.gov/todays-opinions", ""),
            ("START3", "https://dawson.ustaxcourt.gov/todays-orders", ""),
            ("START5", "/petitioners-help", "FAQ58"),
        ],
        [("START4", "No redirect")],
    ),
]


def page_at(path):
    """The page at a site-relative path such as "/dawson", or None."""
    site = Site.objects.filter(is_default_site=True).select_related("root_page").first()
    if site is None:
        raise CommandError("No default site is configured.")
    url_path = site.root_page.url_path + path.strip("/") + "/"
    return Page.objects.filter(url_path=url_path).first()


class Command(BaseCommand):
    help = "TEMPORARY: create test fragment redirects for the old DAWSON FAQ pages."

    def add_arguments(self, parser):
        parser.add_argument(
            "--unpublish-old-pages",
            action="store_true",
            help="Also unpublish the old FAQ pages so the redirects take effect.",
        )
        parser.add_argument(
            "--undo",
            action="store_true",
            help="Delete these redirects and republish any unpublished old FAQ pages.",
        )

    def handle(self, *args, **options):
        if options["undo"]:
            self.undo()
            return
        with transaction.atomic():
            for old_path, rules, skipped in REDIRECTS:
                self.create_redirect(old_path, rules, skipped)
        if options["unpublish_old_pages"]:
            self.unpublish_old_pages()
        self.print_try_these()

    def create_redirect(self, old_path, rules, skipped):
        fallback_page = page_at(PLACEHOLDER_FALLBACK)
        if fallback_page is None:
            raise CommandError(f"Fallback page {PLACEHOLDER_FALLBACK} not found.")

        redirect = FragmentRedirect.objects.filter(old_path=old_path).first()
        if redirect is None:
            redirect = FragmentRedirect(old_path=old_path)
        redirect.fallback_page = fallback_page
        redirect.fallback_anchor = ""
        redirect.note = NOTE
        redirect.full_clean()
        redirect.save()
        FragmentRedirectRule.objects.filter(redirect=redirect).delete()

        self.stdout.write(
            self.style.MIGRATE_HEADING(f"{old_path} (fallback {PLACEHOLDER_FALLBACK})")
        )
        for order, (fragment, target_path, anchor) in enumerate(rules):
            if target_path.startswith(("http://", "https://")):
                rule = FragmentRedirectRule(
                    redirect=redirect,
                    fragment=fragment,
                    external_url=target_path,
                    sort_order=order,
                )
                rule.full_clean()
                rule.save()
                self.stdout.write(f"  #{fragment} -> {target_path}")
                continue
            target_page = page_at(target_path)
            if target_page is None:
                self.stdout.write(
                    self.style.WARNING(
                        f"  #{fragment}: skipped, {target_path} not found"
                    )
                )
                continue
            rule = FragmentRedirectRule(
                redirect=redirect,
                fragment=fragment,
                target_page=target_page,
                target_anchor=anchor,
                sort_order=order,
            )
            target = target_path + (f"#{anchor}" if anchor else "")
            try:
                rule.full_clean()
            except ValidationError as e:
                codes = {err.code for errs in e.error_dict.values() for err in errs}
                if codes != {ANCHOR_MISSING}:
                    raise
                self.stdout.write(
                    self.style.WARNING(
                        f"  #{fragment} -> {target}: created, but #{anchor} isn't on "
                        "that page here (it lands at the top of the page)"
                    )
                )
            else:
                self.stdout.write(f"  #{fragment} -> {target}")
            rule.save()
        for fragment, why in skipped:
            self.stdout.write(f"  #{fragment}: no rule ({why}), uses the fallback")

    def old_pages(self):
        pages = [page_at(old_path) for old_path, _, _ in REDIRECTS]
        return [page for page in pages if page is not None]

    def unpublish_old_pages(self):
        for page in self.old_pages():
            if page.live:
                page.unpublish()
                self.stdout.write(f"Unpublished {page.url_path}")

    def undo(self):
        old_paths = [old_path for old_path, _, _ in REDIRECTS]
        deleted, _ = FragmentRedirect.objects.filter(old_path__in=old_paths).delete()
        self.stdout.write(
            f"Deleted {deleted} fragment redirect objects (including rules)."
        )
        for page in self.old_pages():
            revision = page.get_latest_revision()
            if not page.live and revision is not None:
                revision.publish()
                self.stdout.write(f"Republished {page.url_path}")

    def print_try_these(self):
        self.stdout.write(self.style.SUCCESS("\nDone. Try, for example:"))
        for url in (
            "/dawson-faqs-basics/#FAQS2",
            "/dawson-faqs-case-management/#FAQS1",
            "/dawson-faqs-case-management/#FAQS6",
            "/dawson-faqs-searches-public-access/#START3",
            "/dawson-faqs-training-and-support/",
        ):
            self.stdout.write(f"  {url}")
        if any(page.live for page in self.old_pages()):
            self.stdout.write(
                self.style.WARNING(
                    "Some old pages are still published, so their redirects aren't "
                    "active yet. Rerun with --unpublish-old-pages."
                )
            )
