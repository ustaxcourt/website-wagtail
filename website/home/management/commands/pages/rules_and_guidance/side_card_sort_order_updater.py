import logging

from django.db import transaction

from home.management.commands.pages.rules_and_guidance.side_card_seed_data import (
    CLERKS_OFFICE_SORT_ORDER,
    HELPFUL_LINKS_SORT_ORDER,
    NEED_LEGAL_HELP_SORT_ORDER,
)
from home.models import PetitionerExperiencePage
from home.models.utils.execute_script import ExecuteScript

logger = logging.getLogger(__name__)


class SideCardSortOrderUpdater:
    """
    Give side cards created before sort_order was seeded an explicit order.

    The side card initializers only run once per environment, so cards already
    on QA and the sandboxes keep a NULL sort_order and come back in whatever
    order the database picks. This sets it by header title, then republishes
    the page so its latest revision matches the saved cards.
    """

    COMMAND_NAME = "Set sort order on existing side cards"
    SORT_ORDER_BY_TITLE = {
        "Helpful Links": HELPFUL_LINKS_SORT_ORDER,
        "Clerk's Office": CLERKS_OFFICE_SORT_ORDER,
        "Need Legal Help?": NEED_LEGAL_HELP_SORT_ORDER,
    }

    def update(self):
        pages = list(
            PetitionerExperiencePage.objects.filter(
                side_cards__sort_order__isnull=True,
                side_cards__header_title__in=self.SORT_ORDER_BY_TITLE,
            ).distinct()
        )
        if not pages:
            return "No side cards needed a sort order."

        if any(page.has_unpublished_changes for page in pages):
            logger.warning(
                "Pages with side cards have unpublished changes; "
                "skipping the side card sort order update."
            )
            return None

        cards_updated = 0
        for page in pages:
            for card in page.side_cards.all():
                if (
                    card.sort_order is None
                    and card.header_title in self.SORT_ORDER_BY_TITLE
                ):
                    card.sort_order = self.SORT_ORDER_BY_TITLE[card.header_title]
                    card.save()
                    cards_updated += 1
            page.save_revision().publish()

        return (
            f"Set sort order on {cards_updated} side cards across {len(pages)} pages."
        )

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
                message = self.update()
                if message is None:
                    return 0
                ExecuteScript.create_script(
                    self.COMMAND_NAME,
                    execution_status="SUCCESS",
                    execution_log=message,
                )
        except Exception as error:
            logger.exception("Failed to set the side card sort order.")
            ExecuteScript.create_script(
                self.COMMAND_NAME,
                execution_status="FAILURE",
                execution_log=f"<strong>Error:</strong> {error}",
            )
            raise

        return 0
