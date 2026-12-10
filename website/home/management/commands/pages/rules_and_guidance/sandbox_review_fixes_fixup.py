"""Sandbox-only data fix for pages already created there.

The guide initializers only fill empty pages, so these two content edits
would not reach pages an earlier deploy created. This applies them once.
It lives on the sandbox branch only and is not part of any story branch.
"""

import json
import logging

from home.management.commands.pages.page_initializer import PageInitializer
from home.models.pages.petitioner_experience import PetitionerExperiencePage
from home.models.utils.execute_script import ExecuteScript

logger = logging.getLogger(__name__)

# (page slug, old text, new text) applied to the page body's JSON.
REPLACEMENTS = (
    (
        "dawson-how-to-search-for-an-order",
        "<p><b>Petitioner/Public</b></p><p>To access",
        "<p><b>Petitioner/Public</b><br/>To access",
    ),
    (
        "dawson-how-to-search-for-an-order",
        "<p><b>Practitioner</b></p><p>To access",
        "<p><b>Practitioner</b><br/>To access",
    ),
    (
        "dawson-troubleshoot-file-uploads",
        "PDF files. Review the document for a",
        "PDF files.</p><p>Review the document for a",
    ),
)


class SandboxReviewFixesFixup(PageInitializer):
    SCRIPT_NAME = "SANDBOX: Order guide labels and troubleshoot error #5 line break"

    def create(self):
        for slug in dict.fromkeys(slug for slug, _, _ in REPLACEMENTS):
            page = PetitionerExperiencePage.objects.filter(slug=slug).first()
            if page is None:
                logger.info(f"- {slug} not found; nothing to fix.")
                continue
            text = json.dumps(page.body.get_prep_value())
            for target, old, new in REPLACEMENTS:
                if target == slug:
                    text = text.replace(old, new)
            page.body = json.loads(text)
            page.save_revision().publish()
            logger.info(f"- Updated {slug}.")

    def run(self):
        if ExecuteScript.command_exists(self.SCRIPT_NAME):
            return 0
        script_entry = ExecuteScript.create_script(self.SCRIPT_NAME)
        try:
            self.create()
            script_entry.execution_status = "SUCCESS"
            script_entry.execution_log = "Sandbox pages updated."
            script_entry.save()
        except Exception as e:
            logger.error(e)
            script_entry.execution_status = "FAILURE"
            script_entry.execution_log = f"<strong>Error:</strong> {e}"
            script_entry.save()
            raise
