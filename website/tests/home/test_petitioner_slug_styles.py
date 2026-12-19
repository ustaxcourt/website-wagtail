import re
from pathlib import Path

from django.conf import settings

PAGES = Path(settings.BASE_DIR) / "home" / "management" / "commands" / "pages"
CSS_FILES = [
    Path(settings.BASE_DIR) / "app" / "static" / "css" / "includes" / name
    for name in ("petitioner_experience.css", "enhanced_standard.css")
]

# Page slugs that petitioner_experience.css styles through the "<slug>-page" wrapper
# class, and the initializer that creates each page. Renaming a slug in the admin or in
# the initializer silently drops these styles, so they are pinned here.
SLUG_STYLED_PAGES = {
    "dawson-user-guides": "dawson_user_guides_page.py",
    "dawson-how-to-search-for-a-case": "dawson_how_to_search_for_a_case.py",
    "dawson-how-to-search-for-an-order": "dawson_how_to_search_for_an_order.py",
    "dawson-how-to-pay-filing-fee": "dawson_how_to_pay_filing_fee.py",
    "dawson-how-to-view-dashboard": "dawson_how_to_view_dashboard.py",
    "dawson-how-to-e-file-a-petition": "dawson_how_to_efile_petition.py",
    "dawson-how-to-update-contact-info": "dawson_how_to_update_contact_info.py",
    "dawson-how-to-search-for-an-opinion": "dawson_how_to_search_for_an_opinion.py",
    "dawson-troubleshoot-file-uploads": "dawson_troubleshoot_file_uploads.py",
    "petitioners-forms": "petitioners_forms.py",
    "petitioners-guidance": "petitioners_guidance.py",
    "petitioners-prepare-to-file": "petitioners_prepare_to_file.py",
    "petitioners-timeline": "petitioners_timeline.py",
}


def slugs_used_in_css():
    found = set()
    for css in CSS_FILES:
        found |= set(
            re.findall(r"\.((?:dawson|petitioners)-[a-z0-9-]+)-page\b", css.read_text())
        )
    return found


def test_every_slug_the_css_depends_on_is_listed():
    # Fails when a new slug-scoped rule is added without pinning its slug here.
    assert slugs_used_in_css() == set(SLUG_STYLED_PAGES)


def test_initializers_still_create_the_pages_with_those_slugs():
    for slug, filename in SLUG_STYLED_PAGES.items():
        (path,) = PAGES.rglob(filename)
        source = path.read_text()
        assert f'"{slug}"' in source, f"{filename} no longer creates slug {slug!r}"
