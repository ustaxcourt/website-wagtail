"""
Retire the five old DAWSON FAQ pages in favor of the single page (WEB-14).

The old pages are unpublished, not deleted, so an editor can bring one back.
"""

import logging

from django.db import transaction
from wagtail.models import Page

from wagtail.contrib.redirects.models import Redirect

from home.models import NavigationMenu, SideCard
from home.models.utils.execute_script import ExecuteScript

logger = logging.getLogger(__name__)

OLD_SLUGS = [
    "dawson-faqs-basics",
    "dawson-faqs-account-management",
    "dawson-faqs-case-management",
    "dawson-faqs-training-and-support",
    "dawson-faqs-searches-public-access",
]


def _replace_pages(data, old_ids, new_id):
    """Point every "page" value in raw menu data that is in old_ids at new_id."""
    changed = False
    if isinstance(data, dict):
        if data.get("page") in old_ids:
            data["page"] = new_id
            changed = True
        children = data.values()
    elif isinstance(data, list):
        children = data
    else:
        return False
    for child in children:
        changed = _replace_pages(child, old_ids, new_id) or changed
    return changed


class DawsonFaqsConsolidation:
    COMMAND_NAME = "WEB-14: Retire the old DAWSON FAQ pages"

    def update(self):
        """Returns a log message, or None if the new page isn't there yet."""
        new_page = Page.objects.filter(slug="dawson-faqs", live=True).first()
        if new_page is None:
            logger.warning("No published 'dawson-faqs' page; keeping the old pages.")
            return None

        old_pages = list(Page.objects.filter(slug__in=OLD_SLUGS))
        old_ids = {page.pk for page in old_pages}
        self._update_navigation(old_ids, new_page.pk)
        self._update_side_cards(old_ids)

        unpublished = 0
        for page in old_pages:
            if page.live:
                page.unpublish()
                unpublished += 1
        for slug in OLD_SLUGS:
            Redirect.objects.get_or_create(
                old_path=f"/{slug}",
                site=None,
                defaults={"redirect_page": new_page, "is_permanent": True},
            )
        return f"Unpublished {unpublished} old DAWSON FAQ pages and redirected them."

    def _update_navigation(self, old_ids, new_id):
        for menu in NavigationMenu.objects.all():
            data = list(menu.menu_items.raw_data)
            if _replace_pages(data, old_ids, new_id):
                menu.menu_items = menu.menu_items.stream_block.to_python(data)
                menu.save()
                menu.save_revision().publish()

    def _update_side_cards(self, old_ids):
        """Side card links to an old page go to the user guides, which has the videos."""
        guides = Page.objects.filter(slug="dawson-user-guides").first()
        if guides is None:
            return
        pages = set()
        for card in SideCard.objects.all():
            changed = False
            data = list(card.links.raw_data)
            for link in data:
                for url in link["value"].get("url", []):
                    if url["type"] == "internal_page" and url["value"] in old_ids:
                        url["value"] = guides.pk
                        changed = True
            if changed:
                card.links = card.links.stream_block.to_python(data)
                card.save()
                pages.add(card.page)
        # The editor loads side cards from the latest revision, so record them.
        for page in pages:
            if not page.has_unpublished_changes:
                page.save_revision().publish()

    def run(self):
        if ExecuteScript.command_exists(self.COMMAND_NAME):
            logger.info(f"Script '{self.COMMAND_NAME}' already exists. Skipping.")
            return 0

        with transaction.atomic():
            message = self.update()
            if message is not None:
                ExecuteScript.create_script(
                    self.COMMAND_NAME,
                    execution_status="SUCCESS",
                    execution_log=message,
                )
        return 0
