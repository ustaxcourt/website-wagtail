import json
import logging

from django.db import transaction
from wagtail.models import Page

from home.models.pages.petitioner_experience import PetitionerExperiencePage
from home.models.utils.execute_script import ExecuteScript

logger = logging.getLogger(__name__)


class PetitionersPrepareToFileEfileLinkUpdater:
    """Point the Prepare to File note at the new e-file guide.

    The seed only changes newly created pages, so pages that already exist keep the
    link to the old e-filing guide. This replaces that link once, in place, so other
    editor changes survive.
    """

    COMMAND_NAME = "WAG-1442: Prepare to File links to the DAWSON e-file guide"
    PAGE_SLUG = "petitioners-prepare-to-file"
    OLD_LINK = 'href=\\"/efile-a-petition\\"'
    NEW_LINK = 'href=\\"/dawson-how-to-e-file-a-petition\\"'

    def update(self):
        """Returns a log message, or None if the page isn't ready (nothing is recorded)."""
        page = Page.objects.filter(slug=self.PAGE_SLUG).first()
        if page is None:
            logger.warning(f"'{self.PAGE_SLUG}' page not found. Skipping link update.")
            return None
        if page.has_unpublished_changes:
            logger.warning(
                f"'{self.PAGE_SLUG}' has unpublished changes; deferring link update."
            )
            return None

        page = page.specific
        if not isinstance(page, PetitionerExperiencePage):
            logger.warning(f"'{self.PAGE_SLUG}' is not a Petitioner Experience page.")
            return None

        text = json.dumps(page.body.get_prep_value())
        if self.OLD_LINK not in text:
            return "Prepare to File page has no link to the old e-filing guide."

        page.body = json.loads(text.replace(self.OLD_LINK, self.NEW_LINK))
        page.save_revision().publish()
        return "Updated the Prepare to File link to the DAWSON e-file guide."

    def run(self):
        if ExecuteScript.objects.filter(
            command_name=self.COMMAND_NAME,
            execution_type="ONETIME",
            execution_status="SUCCESS",
        ).exists():
            logger.info(f"Script '{self.COMMAND_NAME}' already succeeded. Skipping.")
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
        except Exception as e:
            logger.error(e)
            ExecuteScript.create_script(
                self.COMMAND_NAME,
                execution_status="FAILURE",
                execution_log=f"<strong>Error:</strong> {e}",
            )
            raise
