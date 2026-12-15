"""Sandbox-only data fix for pages already created there.

The guide initializers only fill empty pages, so these two content edits
would not reach pages an earlier deploy created. This applies them once.
It lives on the sandbox branch only and is not part of any story branch.
"""

import json
import logging

from home.management.commands.pages.page_initializer import PageInitializer
from home.management.commands.pages.rules_and_guidance.dawson_troubleshoot_file_uploads import (
    HIDE_TITLE_COMMAND_NAME,
    PAGE_SLUG as TROUBLESHOOT_SLUG,
    RESTORE_BODY_COMMAND_NAME,
)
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


class SandboxResetTroubleshootPage(PageInitializer):
    """Empties an out-of-date troubleshoot guide so its initializer rebuilds it.

    Must run before DawsonTroubleshootFileUploads. The initializer only fills a
    page whose body is empty and only once per environment, so this clears the
    body and the two run records for those steps.
    """

    SCRIPT_NAME = "SANDBOX: Reset troubleshoot file uploads guide for rebuild"

    def create(self):
        page = PetitionerExperiencePage.objects.filter(slug=TROUBLESHOOT_SLUG).first()
        if page is None:
            logger.info("- troubleshoot guide not found; nothing to reset.")
            return
        if "Error Message #5" in json.dumps(page.body.get_prep_value()):
            logger.info("- troubleshoot guide is current; leaving it unchanged.")
            return
        page.body = []
        page.save_revision().publish()
        ExecuteScript.objects.filter(
            command_name__in=[RESTORE_BODY_COMMAND_NAME, HIDE_TITLE_COMMAND_NAME]
        ).delete()
        logger.info("- troubleshoot guide emptied for rebuild.")

    def run(self):
        if ExecuteScript.command_exists(self.SCRIPT_NAME):
            return 0
        script_entry = ExecuteScript.create_script(self.SCRIPT_NAME)
        try:
            self.create()
            script_entry.execution_status = "SUCCESS"
            script_entry.execution_log = "Troubleshoot guide reset."
            script_entry.save()
        except Exception as e:
            logger.error(e)
            script_entry.execution_status = "FAILURE"
            script_entry.execution_log = f"<strong>Error:</strong> {e}"
            script_entry.save()
            raise


class SandboxOpinionIntroFixup(PageInitializer):
    """Splits the opinion guide's intro (one paragraph with line breaks) into paragraphs."""

    SCRIPT_NAME = "SANDBOX: Split opinion guide intro into paragraphs"
    SLUG = "dawson-how-to-search-for-an-opinion"

    def create(self):
        page = PetitionerExperiencePage.objects.filter(slug=self.SLUG).first()
        if page is None:
            logger.info("- opinion guide not found; nothing to fix.")
            return
        body = page.body.get_prep_value()
        changed = False
        for block in body:
            if block["type"] != "detailed_timeline":
                continue
            intro = block["value"].get("introduction") or ""
            if "<br/>" in intro and intro.count("<p") == 1:
                block["value"]["introduction"] = intro.replace("<br/>", "</p><p>")
                changed = True
        if changed:
            page.body = body
            page.save_revision().publish()
            logger.info("- Updated the opinion guide intro.")

    def run(self):
        if ExecuteScript.command_exists(self.SCRIPT_NAME):
            return 0
        script_entry = ExecuteScript.create_script(self.SCRIPT_NAME)
        try:
            self.create()
            script_entry.execution_status = "SUCCESS"
            script_entry.execution_log = "Opinion guide intro updated."
            script_entry.save()
        except Exception as e:
            logger.error(e)
            script_entry.execution_status = "FAILURE"
            script_entry.execution_log = f"<strong>Error:</strong> {e}"
            script_entry.save()
            raise


class SandboxDawsonLogoIconFixup(PageInitializer):
    """Points every DAWSON guide's DAWSON resource tile at the simplified logo.

    The guides were first built with DAWSON_icon.svg. Pages already created here
    keep the old file, so swap its id for the DAWSON_logo.svg document's id.
    """

    SCRIPT_NAME = "SANDBOX: DAWSON resource tiles use the DAWSON logo"
    OLD_FILENAME = "DAWSON_icon.svg"
    NEW_FILENAME = "DAWSON_logo.svg"

    def create(self):
        from django.db.models import Q
        from wagtail.documents import get_document_model

        Document = get_document_model()
        old_ids = list(
            Document.objects.filter(
                Q(title=self.OLD_FILENAME) | Q(file__startswith="documents/DAWSON_icon")
            ).values_list("pk", flat=True)
        )
        if not old_ids:
            logger.info("- no DAWSON_icon.svg document; nothing to swap.")
            return
        new_doc = self.load_document_from_documents_dir(
            subdirectory=None,
            filename=self.NEW_FILENAME,
            title=self.NEW_FILENAME,
        )
        pages = PetitionerExperiencePage.objects.filter(slug__startswith="dawson-")
        for page in pages:
            text = json.dumps(
                {
                    "body": page.body.get_prep_value(),
                    "cards": page.resource_cards.get_prep_value(),
                }
            )
            new_text = text
            for old_id in old_ids:
                new_text = new_text.replace(
                    f'"svg_file": {old_id}}}', f'"svg_file": {new_doc.pk}}}'
                ).replace(f'"svg_file": {old_id},', f'"svg_file": {new_doc.pk},')
            if new_text == text:
                continue
            data = json.loads(new_text)
            page.body = data["body"]
            page.resource_cards = data["cards"]
            page.save_revision().publish()
            logger.info(f"- Swapped the DAWSON icon on {page.slug}.")

    def run(self):
        if ExecuteScript.command_exists(self.SCRIPT_NAME):
            return 0
        script_entry = ExecuteScript.create_script(self.SCRIPT_NAME)
        try:
            self.create()
            script_entry.execution_status = "SUCCESS"
            script_entry.execution_log = "DAWSON tiles updated."
            script_entry.save()
        except Exception as e:
            logger.error(e)
            script_entry.execution_status = "FAILURE"
            script_entry.execution_log = f"<strong>Error:</strong> {e}"
            script_entry.save()
            raise


class SandboxRevertDawsonLogoIconFixup(PageInitializer):
    """Undoes the logo swap: UX has not finalized the icon yet.

    Points the tiles back at DAWSON_icon.svg.
    """

    SCRIPT_NAME = "SANDBOX: DAWSON resource tiles back to DAWSON_icon.svg"
    OLD_FILENAME = "DAWSON_logo.svg"
    NEW_FILENAME = "DAWSON_icon.svg"

    def create(self):
        from django.db.models import Q
        from wagtail.documents import get_document_model

        Document = get_document_model()
        old_ids = list(
            Document.objects.filter(
                Q(title=self.OLD_FILENAME) | Q(file__startswith="documents/DAWSON_logo")
            ).values_list("pk", flat=True)
        )
        if not old_ids:
            logger.info("- no DAWSON_icon.svg document; nothing to swap.")
            return
        new_doc = self.load_document_from_documents_dir(
            subdirectory=None,
            filename=self.NEW_FILENAME,
            title=self.NEW_FILENAME,
        )
        pages = PetitionerExperiencePage.objects.filter(slug__startswith="dawson-")
        for page in pages:
            text = json.dumps(
                {
                    "body": page.body.get_prep_value(),
                    "cards": page.resource_cards.get_prep_value(),
                }
            )
            new_text = text
            for old_id in old_ids:
                new_text = new_text.replace(
                    f'"svg_file": {old_id}}}', f'"svg_file": {new_doc.pk}}}'
                ).replace(f'"svg_file": {old_id},', f'"svg_file": {new_doc.pk},')
            if new_text == text:
                continue
            data = json.loads(new_text)
            page.body = data["body"]
            page.resource_cards = data["cards"]
            page.save_revision().publish()
            logger.info(f"- Swapped the DAWSON icon on {page.slug}.")

    def run(self):
        if ExecuteScript.command_exists(self.SCRIPT_NAME):
            return 0
        script_entry = ExecuteScript.create_script(self.SCRIPT_NAME)
        try:
            self.create()
            script_entry.execution_status = "SUCCESS"
            script_entry.execution_log = "DAWSON tiles updated."
            script_entry.save()
        except Exception as e:
            logger.error(e)
            script_entry.execution_status = "FAILURE"
            script_entry.execution_log = f"<strong>Error:</strong> {e}"
            script_entry.save()
            raise
