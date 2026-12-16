# WAG-1416: seed the Fragment Redirects for the old DAWSON FAQ pages.
#
# Each old FAQ page becomes one FragmentRedirect, with one rule per question
# (#FAQS1, #START3, ...) that sends old links to the page's new home. The
# mappings come from the FAQs section of the WAG-1416 acceptance criteria.
#
# What this does not do:
# - It does not unpublish the old FAQ pages. A fragment redirect only takes
#   effect once nothing is published at its old path (the "Status" column in
#   Snippets > Fragment redirects shows which are still waiting).
# - It skips FAQs marked "No redirect", which use the fallback, and the two
#   FAQs that point to files, because a rule can only target a page or an
#   http(s) URL.
# - It never overwrites a redirect that already exists for an old path.
#
# The fallback (/dawson) is a placeholder until the product owner picks one per
# page.

from django.db import migrations

NOTE = "Created by migration 0175 from the WAG-1416 FAQ redirect mappings"
FALLBACK_PATH = "/dawson"

# (old path, [(fragment, target path or external URL, target anchor)])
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
    ),
    (
        "/dawson-faqs-account-management",
        [
            ("FAQS1", "/dawson", ""),
            ("FAQS2", "/dawson", ""),
            ("FAQS3", "/dawson", ""),
            # FAQS4, FAQS5, FAQS8, FAQS9: no redirect
            ("FAQS6", "https://app.dawson.ustaxcourt.gov/forgot-password", ""),
            ("FAQS7", "/dawson-how-to-update-contact-info", ""),
        ],
    ),
    (
        "/dawson-faqs-case-management",
        [
            ("FAQS1", "/petitioners-help", "FAQ2"),
            ("FAQS2", "/dawson-how-to-pay-filing-fee", ""),
            # FAQS3: no redirect
            # FAQS4 (efiling_in_consolidated_cases.mp4) and FAQS5 (rule-21.pdf)
            # point to files, which a rule can't target.
            ("FAQS6", "/dawson-troubleshoot-file-uploads", ""),
            ("FAQS7", "/dawson-troubleshoot-file-uploads", ""),
        ],
    ),
    (
        "/dawson-faqs-training-and-support",
        [
            ("FAQS1", "/dawson-user-guides", ""),
            ("FAQS2", "/petitioners-help", "FAQ14"),
        ],
    ),
    (
        "/dawson-faqs-searches-public-access",
        [
            ("START1", "/dawson-user-guides", ""),
            ("START2", "https://dawson.ustaxcourt.gov/todays-opinions", ""),
            ("START3", "https://dawson.ustaxcourt.gov/todays-orders", ""),
            # START4: no redirect
            ("START5", "/petitioners-help", "FAQ58"),
        ],
    ),
]


def _page_at(apps, path):
    """The page at a site-relative path such as "/dawson", or None."""
    Site = apps.get_model("wagtailcore", "Site")
    Page = apps.get_model("wagtailcore", "Page")
    site = Site.objects.filter(is_default_site=True).select_related("root_page").first()
    if site is None:
        return None
    url_path = site.root_page.url_path + path.strip("/") + "/"
    return Page.objects.filter(url_path=url_path).first()


def create_redirects(apps, schema_editor):
    FragmentRedirect = apps.get_model("home", "FragmentRedirect")
    FragmentRedirectRule = apps.get_model("home", "FragmentRedirectRule")

    # A fresh database (CI, a new developer) has no DAWSON pages yet.
    fallback_page = _page_at(apps, FALLBACK_PATH)
    if fallback_page is None:
        return

    for old_path, rules in REDIRECTS:
        if FragmentRedirect.objects.filter(old_path=old_path).exists():
            continue
        redirect = FragmentRedirect.objects.create(
            old_path=old_path, fallback_page=fallback_page, note=NOTE
        )
        for order, (fragment, target, anchor) in enumerate(rules):
            if target.startswith(("http://", "https://")):
                FragmentRedirectRule.objects.create(
                    redirect=redirect,
                    fragment=fragment,
                    external_url=target,
                    sort_order=order,
                )
                continue
            target_page = _page_at(apps, target)
            if target_page is None:
                # Leave the fragment out; it uses the fallback.
                continue
            FragmentRedirectRule.objects.create(
                redirect=redirect,
                fragment=fragment,
                target_page=target_page,
                target_anchor=anchor,
                sort_order=order,
            )


def delete_redirects(apps, schema_editor):
    """Delete only the redirects this migration created, not ones edited since."""
    FragmentRedirect = apps.get_model("home", "FragmentRedirect")
    FragmentRedirect.objects.filter(
        old_path__in=[old_path for old_path, _ in REDIRECTS], note=NOTE
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("home", "0174_fragmentredirect"),
    ]

    operations = [
        migrations.RunPython(create_redirects, delete_redirects),
    ]
