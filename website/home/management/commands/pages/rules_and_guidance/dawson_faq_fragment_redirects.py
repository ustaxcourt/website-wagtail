import logging

from django.db import transaction
from wagtail.models import Page, Site

from home.models import FragmentRedirect, FragmentRedirectRule
from home.models.utils.execute_script import ExecuteScript

logger = logging.getLogger(__name__)

NOTE = "Seeded for WAG-1511 from the old DAWSON FAQ page mappings"

# (old path, fallback path, [(fragment, target path or external URL, target anchor)]).
# Questions the mapping marks "No redirect" have no rule, so they use the fallback.
DAWSON_FAQ_REDIRECTS = [
    (
        "/dawson-faqs-basics",
        "/dawson",
        [
            ("FAQS1", "/dawson", ""),
            ("FAQS2", "/release-notes", ""),
            ("FAQS3", "/court-fees", ""),
            ("FAQS4", "/dawson", ""),
            ("FAQS5", "https://status.ustaxcourt.gov", ""),
            ("FAQS6", "/dawson", ""),
            ("FAQS7", "/dawson", ""),
        ],
    ),
    (
        "/dawson-faqs-account-management",
        "/dawson",
        [
            ("FAQS1", "/dawson", ""),
            ("FAQS2", "/dawson", ""),
            ("FAQS3", "/dawson", ""),
            ("FAQS6", "https://app.dawson.ustaxcourt.gov/forgot-password", ""),
            ("FAQS7", "/dawson-how-to-update-contact-info", ""),
        ],
    ),
    (
        "/dawson-faqs-case-management",
        "/dawson",
        [
            ("FAQS1", "/petitioners-help", "FAQ2"),
            ("FAQS2", "/dawson-how-to-pay-filing-fee", ""),
            ("FAQS4", "/dawson", ""),
            ("FAQS5", "/rules", ""),
            ("FAQS6", "/dawson-troubleshoot-file-uploads", ""),
            ("FAQS7", "/dawson-troubleshoot-file-uploads", ""),
        ],
    ),
    (
        "/dawson-faqs-training-and-support",
        "/dawson-user-guides",
        [
            ("FAQS1", "/dawson-user-guides", ""),
            ("FAQS2", "/petitioners-help", "FAQ14"),
        ],
    ),
    (
        "/dawson-faqs-searches-public-access",
        "/dawson-user-guides",
        [
            ("START1", "/dawson-user-guides", ""),
            ("START2", "https://dawson.ustaxcourt.gov/todays-opinions", ""),
            ("START3", "https://dawson.ustaxcourt.gov/todays-orders", ""),
            ("START5", "/petitioners-help", "FAQ58"),
        ],
    ),
]


def _is_external(target):
    return target.startswith(("http://", "https://"))


def _page_at(path):
    """The page at a site-relative path such as "/dawson", or None."""
    site = Site.objects.filter(is_default_site=True).select_related("root_page").first()
    if site is None:
        return None
    url_path = site.root_page.url_path + path.strip("/") + "/"
    return Page.objects.filter(url_path=url_path).first()


class DawsonFaqFragmentRedirectsSeeder:
    """
    Create a fragment redirect for each of the five old DAWSON FAQ pages.

    Old links such as /dawson-faqs-basics/#FAQS2 then land on the most specific
    new page. A rule whose target page does not exist yet is logged and left
    out, so that fragment uses the fallback. A redirect that already exists for
    an old path is never changed. The redirects only take effect once the old
    pages are unpublished, which a content editor does by hand.
    """

    COMMAND_NAME = "Seed fragment redirects for the old DAWSON FAQ pages"

    def seed(self):
        missing_fallbacks = [
            fallback
            for _, fallback, _ in DAWSON_FAQ_REDIRECTS
            if _page_at(fallback) is None
        ]
        if missing_fallbacks:
            logger.warning(
                "Fallback pages %s do not exist yet; "
                "skipping the DAWSON FAQ fragment redirects.",
                sorted(set(missing_fallbacks)),
            )
            return None

        created = 0
        skipped_rules = []
        for old_path, fallback_path, rules in DAWSON_FAQ_REDIRECTS:
            if FragmentRedirect.objects.filter(old_path__iexact=old_path).exists():
                logger.info("A fragment redirect for %s already exists.", old_path)
                continue
            redirect = FragmentRedirect.objects.create(
                old_path=old_path,
                fallback_page=_page_at(fallback_path),
                note=NOTE,
            )
            created += 1
            for order, (fragment, target, anchor) in enumerate(rules):
                if _is_external(target):
                    FragmentRedirectRule.objects.create(
                        redirect=redirect,
                        fragment=fragment,
                        external_url=target,
                        sort_order=order,
                    )
                    continue
                target_page = _page_at(target)
                if target_page is None:
                    logger.warning(
                        "%s#%s: no page at %s; that fragment uses the fallback.",
                        old_path,
                        fragment,
                        target,
                    )
                    skipped_rules.append(f"{old_path}#{fragment} -> {target}")
                    continue
                FragmentRedirectRule.objects.create(
                    redirect=redirect,
                    fragment=fragment,
                    target_page=target_page,
                    target_anchor=anchor,
                    sort_order=order,
                )

        message = f"Created {created} fragment redirects."
        if skipped_rules:
            message += " No page found for: " + "; ".join(skipped_rules) + "."
        return message

    def run(self):
        if ExecuteScript.objects.filter(
            command_name=self.COMMAND_NAME,
            execution_type="ONETIME",
            execution_status="SUCCESS",
        ).exists():
            logger.info("Script '%s' already exists. Skipping.", self.COMMAND_NAME)
            return 0

        try:
            with transaction.atomic():
                message = self.seed()
                if message is None:
                    return 0
                ExecuteScript.create_script(
                    self.COMMAND_NAME,
                    execution_status="SUCCESS",
                    execution_log=message,
                )
        except Exception as error:
            logger.exception("Failed to seed the DAWSON FAQ fragment redirects.")
            ExecuteScript.create_script(
                self.COMMAND_NAME,
                execution_status="FAILURE",
                execution_log=f"<strong>Error:</strong> {error}",
            )
            raise

        return 0
