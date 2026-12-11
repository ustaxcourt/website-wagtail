from wagtail.models import Page
from home.management.commands.pages.page_initializer import PageInitializer
from home.models import NavigationRibbon
import logging
from home.models.utils.execute_script import ExecuteScript
from home.models.pages.petitioner_experience import PetitionerExperiencePage


logger = logging.getLogger(__name__)


class DawsonHowToUpdateContactInfo(PageInitializer):
    SLUG = "dawson-how-to-update-contact-info"
    SCRIPT_NAME = "WAG-1450: How to update contact information"
    UPDATE_DEFAULT_EXPAND_COLLAPSE_SCRIPT_NAME = "WAG-1508: Update initial expanded/collapsed state for 'How to update contact information'"

    def __init__(self):
        super().__init__()

    def create(self):
        home_page = Page.objects.get(slug="home")
        self.create_page_info(home_page)

    def create_page_info(self, home_page):
        title = "How to update contact information"

        navigation_ribbon = NavigationRibbon.objects.filter(
            name="Guidance for Petitioners Ribbon"
        ).first()

        if Page.objects.filter(slug=self.SLUG).exists():
            logger.info(f"- {title} page already exists.")
            return

        user_guides_page = Page.objects.get(slug="dawson-user-guides")
        breadcrumb = [
            {
                "type": "breadcrumb",
                "value": {
                    "breadcrumb_title": "DAWSON User Guides & Electronic Filing Instructions",
                    "breadcrumb_page": [
                        {"type": "internal_page", "value": user_guides_page.id}
                    ],
                },
            }
        ]

        logger.info(f"Creating the '{title}' page.")

        new_page = home_page.add_child(
            instance=PetitionerExperiencePage(
                title=title,
                slug=self.SLUG,
                seo_title=title,
                navigation_ribbon=navigation_ribbon,
                search_description=title,
                breadcrumb=breadcrumb,
                show_floating_definitions_button=True,
            )
        )

        new_page.save_revision().publish()

    def update_default_expand_collapse(self):
        existing_page = Page.objects.filter(slug=self.SLUG).first()
        if existing_page:
            page = existing_page.specific
            if not isinstance(page, PetitionerExperiencePage):
                raise TypeError(
                    f"Page '{self.SLUG}' must be a Petitioner Experience page."
                )

            for block in page.body.raw_data:
                if block["type"] == "detailed_timeline":
                    phase_count = 0
                    for phase in block["value"]["phases"]:
                        phase["value"]["default_to_open"] = phase_count == 0
                        phase_count = phase_count + 1
        else:
            raise Exception(
                f"Page '{self.SLUG}' not found. Unable to update default expanded/collapsed state of that page."
            )

        page.save_revision().publish()

    def run(self):
        """Update the Dawson How to update contact information"""

        script_and_function_list = [
            (self.SCRIPT_NAME, self.create),
            (
                self.UPDATE_DEFAULT_EXPAND_COLLAPSE_SCRIPT_NAME,
                self.update_default_expand_collapse,
            ),
        ]
        for script_name, function_to_call in script_and_function_list:
            # Check if script already exists
            if ExecuteScript.command_exists(script_name):
                logger.info(f"Script '{script_name}' already exists. Skipping.")
                return 0

            # Check before recording the script so a missing parent page is retried
            # on the next deploy instead of being permanently marked as run.
            if not Page.objects.filter(slug="dawson-user-guides").exists():
                raise Exception(
                    f"'dawson-user-guides' page not found; cannot run '{script_name}'."
                )

            script_entry = ExecuteScript.create_script(script_name)

            try:
                function_to_call()
                execution_log_text = "Dawson How to update contact information page updated successfully."
                script_entry.execution_status = "SUCCESS"
                script_entry.execution_log = execution_log_text
                script_entry.save()

            except Exception as e:
                logger.error(e)
                script_entry.execution_status = "FAILURE"
                script_entry.execution_log = f"<strong>Error:</strong> {e}"
                script_entry.save()
                raise
