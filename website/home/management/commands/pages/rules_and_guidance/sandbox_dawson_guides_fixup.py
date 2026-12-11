"""Sandbox-only data fix for the DAWSON guides already created there.

The guide initializers only fill empty pages, so guides created by an earlier
deploy keep their old content. This applies the review feedback to them once:
phases collapsed by default and the updated pay.gov link. It lives on the
sandbox branch only and is not part of any story branch.
"""

import logging
from html import escape

from wagtail.models import Page

from home.management.commands.pages.page_initializer import PageInitializer
from home.models.pages.petitioner_experience import PetitionerExperiencePage
from home.models.utils.execute_script import ExecuteScript

logger = logging.getLogger(__name__)

SLUGS = (
    "dawson-how-to-search-for-a-case",
    "dawson-how-to-search-for-an-order",
    "dawson-how-to-view-dashboard",
    "dawson-how-to-pay-filing-fee",
)
OLD_PAY_GOV_URL = "https://www.pay.gov/public/home"
NEW_PAY_GOV_URL = (
    "https://www.pay.gov/public/search/agencyforms?agencyFilters=United+States+Tax+Court"
    "&searchCategory=PAYMENT&searchType=AGENCYPAYMENT&agencyId=1392"
)


class SandboxDawsonGuidesFixup(PageInitializer):
    SCRIPT_NAME = "SANDBOX: Collapse DAWSON guide phases and update pay.gov link"
    ICON_SCRIPT_NAME = "SANDBOX: Use PDF icon for the filing fee waiver tile"

    def create(self):
        for slug in SLUGS:
            page = Page.objects.filter(slug=slug).first()
            if page is None or not isinstance(page.specific, PetitionerExperiencePage):
                logger.info(f"- {slug} not found; nothing to fix.")
                continue
            page = page.specific
            body = page.body.get_prep_value()
            for block in body:
                if block["type"] != "detailed_timeline":
                    continue
                value = block["value"]
                for phase in value["phases"]:
                    phase["value"]["default_to_open"] = False
                if value.get("introduction"):
                    value["introduction"] = value["introduction"].replace(
                        f'href="{OLD_PAY_GOV_URL}"',
                        f'href="{escape(NEW_PAY_GOV_URL)}"',
                    )
            page.body = body
            page.save_revision().publish()
            logger.info(f"- Updated {slug}.")

    def update_waiver_tile_icon(self):
        page = PetitionerExperiencePage.objects.filter(
            slug="dawson-how-to-pay-filing-fee"
        ).first()
        if page is None:
            return
        pdf_icon = self.load_document_from_documents_dir(
            subdirectory=None, filename="PDF_icon.svg", title="PDF_icon.svg"
        )
        cards = page.resource_cards.get_prep_value()
        for card in cards:
            for tile in card["value"]["tiles"]:
                if tile["value"]["title"] == "Application for Waiver of Filing Fee":
                    tile["value"]["icon"]["svg_file"] = pdf_icon.pk
        page.resource_cards = cards
        page.save_revision().publish()

    def run(self):
        self._run_once(self.SCRIPT_NAME, self.create)
        self._run_once(self.ICON_SCRIPT_NAME, self.update_waiver_tile_icon)

    def _run_once(self, name, action):
        if ExecuteScript.command_exists(name):
            return 0
        script_entry = ExecuteScript.create_script(name)
        try:
            action()
            script_entry.execution_status = "SUCCESS"
            script_entry.execution_log = "Sandbox DAWSON guides updated."
            script_entry.save()
        except Exception as e:
            logger.error(e)
            script_entry.execution_status = "FAILURE"
            script_entry.execution_log = f"<strong>Error:</strong> {e}"
            script_entry.save()
            raise
