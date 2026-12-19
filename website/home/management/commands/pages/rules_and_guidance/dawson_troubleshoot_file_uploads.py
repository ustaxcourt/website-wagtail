from wagtail.models import Page
from home.management.commands.pages.page_initializer import PageInitializer
import logging
import uuid
from home.models.utils.execute_script import ExecuteScript
from home.models.pages.petitioner_experience import PetitionerExperiencePage


logger = logging.getLogger(__name__)

PAGE_SLUG = "dawson-troubleshoot-file-uploads"
CREATE_COMMAND_NAME = "WAG-1450: How to troubleshoot file upload errors"
REMOVE_RESOURCES_COMMAND_NAME = (
    "Remove resource cards from How to troubleshoot file upload errors"
)
HIDE_TITLE_COMMAND_NAME = (
    "WAG-1484: Hide duplicate timeline title on How to troubleshoot file upload errors"
)
RESTORE_BODY_COMMAND_NAME = (
    "WAG-1484: Restore missing timeline body on How to troubleshoot file upload errors"
)

UPDATE_DEFAULT_EXPAND_COLLAPSE_COMMAND_NAME = "WAG-1508: Update initial expanded/collapsed state for 'How to troubleshoot file uploads'"

# Same images (and titles) as the DAWSON FAQs page, so existing uploads are reused.
troubleshoot_file_uploads_images = [
    {
        "title": "image of the Dawson faqs case management secured",
        "filename": "dawson_faqs_case_management_secured.jpg",
        "alt": "A PDF open in Adobe with a blue banner and (SECURED) shown at the top of the document",
    },
    {
        "title": "image of the Dawson faqs case management banner",
        "filename": "dawson_faqs_case_management_banner.jpg",
        "alt": "Adobe prompt to save a read-only copy of a signed document",
    },
    {
        "title": "image of the Dawson faqs case management document properties",
        "filename": "dawson_faqs_case_management_properties.jpg",
        "alt": "Adobe Document Properties Security tab with Security Method set to No Security",
    },
]


def _options(
    summary, options, lead="Try one of the following options to resolve the issue:"
):
    items = "".join(f"<li>{option}</li>" for option in options)
    return f"<p>{summary}</p><p>{lead}</p><ul>{items}</ul>"


def _phase(title, instructions, helpful_information=(), bubble_content="number"):
    return {
        "type": "phase",
        "value": {
            "title": title,
            "date_range": "",
            "bubble_content": bubble_content,
            "instructions": instructions,
            "your_tasks": [],
            "helpful_information": [
                {
                    "type": "item",
                    "value": {
                        "icon": "help",
                        "information": f"<p>{information}</p>",
                        "information_subtext": f"<p>{subtext}</p>",
                    },
                    "id": str(uuid.uuid4()),
                }
                for information, subtext in helpful_information
            ],
        },
    }


class DawsonTroubleshootFileUploads(PageInitializer):
    def __init__(self):
        super().__init__()

    def create(self):
        home_page = Page.objects.get(slug="home")
        self.create_page_info(home_page)

    def hide_timeline_title(self):
        """The page heading already shows the title, so hide the timeline's copy."""
        page = PetitionerExperiencePage.objects.filter(slug=PAGE_SLUG).first()
        if page is None:
            logger.warning(f"Page '{PAGE_SLUG}' not found; timeline title unchanged.")
            return

        body = page.body.get_prep_value()
        changed = False
        for block in body:
            if block["type"] == "detailed_timeline" and block["value"].get(
                "show_title", True
            ):
                block["value"]["show_title"] = False
                changed = True
        if not changed:
            return

        page.body = body
        page.save_revision().publish()

    def restore_missing_body(self):
        """Restore the initializer's timeline only when the existing page body is empty."""
        page = Page.objects.filter(slug=PAGE_SLUG).first()
        if page is None:
            self._check_parent()
            self.create()
            return

        page = page.specific
        if not isinstance(page, PetitionerExperiencePage):
            raise TypeError(
                f"Page '{PAGE_SLUG}' must be a PetitionerExperiencePage, "
                f"not {type(page).__name__}."
            )
        if page.body:
            logger.info(
                f"Page '{PAGE_SLUG}' already has body content; leaving it unchanged."
            )
            return

        logger.info(f"Restoring the missing body on page '{PAGE_SLUG}'.")
        self.create_page_info(Page.objects.get(slug="home"), update_existing=True)

    def remove_resource_cards(self):
        """Clears the Resources column from a page created while it still had one."""
        page = PetitionerExperiencePage.objects.filter(slug=PAGE_SLUG).first()
        if page is None:
            logger.warning(f"Page '{PAGE_SLUG}' not found; no resource cards removed.")
            return
        if not page.resource_cards:
            logger.info(f"Page '{PAGE_SLUG}' has no resource cards.")
            return

        page.resource_cards = []
        page.save_revision().publish()

    def create_page_info(self, home_page, update_existing=False):
        slug = PAGE_SLUG
        title = "How to troubleshoot file upload errors"

        existing_page = Page.objects.filter(slug=slug).first()
        if existing_page:
            existing_page = existing_page.specific
            if not update_existing or existing_page.body:
                logger.info(f"- {title} page already exists.")
                return
            if not isinstance(existing_page, PetitionerExperiencePage):
                raise TypeError(
                    f"Page '{slug}' must be a PetitionerExperiencePage, "
                    f"not {type(existing_page).__name__}."
                )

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

        images = {}
        for image in troubleshoot_file_uploads_images:
            uploaded = self.load_image_from_images_dir(
                "dawson", image["filename"], image["title"]
            )
            images[image["filename"]] = (
                f'<embed alt="{image["alt"]}" embedtype="image" format="fullwidth" id="{uploaded.id}"/>'
                if uploaded
                else ""
            )

        logger.info(f"Creating the '{title}' page.")

        new_page = PetitionerExperiencePage(
            title=title,
            slug=slug,
            seo_title=title,
            search_description=title,
            breadcrumb=breadcrumb,
            show_floating_definitions_button=True,
            body=[
                {
                    "type": "detailed_timeline",
                    "value": {
                        "title": title,
                        "introduction": (
                            "<p>If you receive an error while uploading a document in DAWSON, "
                            "the issue is often related to file size, PDF format, browser "
                            "settings, network restrictions, or document security settings.</p>"
                            "<p>Use the steps below to identify and resolve the most common "
                            "upload errors.</p>"
                        ),
                        "show_title": False,
                        "show_numbers_in_bubbles": True,
                        "phases": [
                            _phase(
                                "Error Message #1: File size too big",
                                _options(
                                    "DAWSON could not upload the document because the file "
                                    "exceeds the maximum upload size limit.",
                                    [
                                        "Check the size of the document you are uploading. "
                                        "Documents uploaded to DAWSON must be 250 MB or less.",
                                        "If a document exceeds 250 MB, divide it into multiple "
                                        "files before uploading.",
                                    ],
                                ),
                            ),
                            _phase(
                                "Error Message #2: The file is corrupt or in an unsupported PDF format",
                                _options(
                                    "DAWSON cannot process PDF files that are damaged, improperly "
                                    "created, or saved in an unsupported format. Creating a new PDF "
                                    "often resolves these issues.",
                                    [
                                        "Re-save the file and confirm it opens properly in Adobe "
                                        "Acrobat. Verify that the PDF opens without error before "
                                        "uploading it again.",
                                        "Save the document using Print to PDF. Creating a new PDF "
                                        "may resolve formatting or compatibility issues.",
                                        "Print the document and scan it as a new PDF. A newly "
                                        "scanned PDF may upload successfully if the original file "
                                        "is damaged or unsupported.",
                                    ],
                                ),
                            ),
                            _phase(
                                "Error Message #3: Your firewall or network may be preventing submission",
                                _options(
                                    "DAWSON could not complete the upload because a network or "
                                    "firewall setting may be blocking the connection.",
                                    [
                                        "Try uploading the document using a different network or "
                                        "Wi-Fi connection. Testing another network can help "
                                        "determine whether your current network is blocking the "
                                        "upload.",
                                        "If the upload succeeds on another network, the issue may "
                                        "be caused by a network or firewall restriction.",
                                        "If necessary, contact your network administrator. They "
                                        "may need to adjust firewall settings to allow document "
                                        "submissions to DAWSON.",
                                    ],
                                ),
                            ),
                            _phase(
                                "Error Message #4: There is a problem with this file",
                                _options(
                                    "DAWSON could not upload the selected "
                                    "document. This may be related to the file itself or the "
                                    "browser being used.",
                                    [
                                        "Verify that your browser is up to date.",
                                        "Install any available browser updates.",
                                        "Try uploading the file again after updating your browser.",
                                    ],
                                ),
                                helpful_information=[
                                    (
                                        "What are the technical requirements for accessing DAWSON?",
                                        "To use DAWSON, you only need an internet connection and a "
                                        "current web browser. DAWSON works with Chrome, Microsoft "
                                        "Edge, Firefox, and Safari. You do not need to install any "
                                        "software. "
                                        'View <a href="/petitioners-help">full FAQ</a> for more details.',
                                    ),
                                ],
                            ),
                            _phase(
                                "Error Message #5: The file is encrypted or password protected",
                                "<p>If you signed your document electronically using a program "
                                "such as Adobe Acrobat, the file may have been automatically saved "
                                "as a read-only or secured document. DAWSON cannot accept encrypted "
                                "or password-protected PDF files.</p>"
                                "<p>Review the document for a "
                                '"(SECURED)" banner or security settings before attempting to '
                                "upload it again.</p>"
                                f"{images['dawson_faqs_case_management_secured.jpg']}<hr/>"
                                '<p><b>If you see "(SECURED)" at the top of the document</b></p>'
                                "<p>Do ONE of the following steps below to create a new unsecured "
                                "document file for your submission:</p><ol><li>Create a new document "
                                "file, and when signing it, decline Adobe's prompt to save a read-only "
                                'copy by clicking "Cancel" on the screen when prompted. This will '
                                "prevent Adobe from automatically applying security measures to the "
                                "file.</li><li>Print the document and scan it back in as a new document "
                                "file. The new file will not have the security measures applied.</li></ol>"
                                f"{images['dawson_faqs_case_management_banner.jpg']}<hr/>"
                                '<p><b>If you do not see "(SECURED)" at the top of the document</b></p>'
                                '<p>If you do NOT see the above banner or "(SECURED)" in the '
                                "document window, follow these steps.</p>"
                                "<ol>"
                                "<li>Right-click in the document.</li>"
                                "<li>Choose Document Properties from the options.</li>"
                                "<li>Click on the Security tab.</li>"
                                '<li>In the dropdown menu labeled Security Method, select "No Security".</li>'
                                "<li>Click OK.</li>"
                                "<li>Save the document. You should now be able to upload the "
                                "document to DAWSON without error.</li>"
                                "</ol>"
                                f"{images['dawson_faqs_case_management_properties.jpg']}",
                                helpful_information=[
                                    (
                                        "What digital signatures are accepted in DAWSON?",
                                        "You may upload documents with a handwritten signature "
                                        "scanned into a PDF, use an electronic signature tool such "
                                        "as Adobe Acrobat or DocuSign, or upload documents "
                                        "containing high-resolution images or digitized signatures. "
                                        "Documents must be uploaded without encryption or password "
                                        "protection. View "
                                        '<a href="/petitioners-help">full FAQ</a> for more details.',
                                    ),
                                ],
                            ),
                            _phase(
                                "Additional Troubleshooting",
                                _options(
                                    "If the upload continues to fail after following the "
                                    "recommended troubleshooting steps, additional assistance "
                                    "may be required.",
                                    [
                                        'Contact <a href="mailto:dawson.support@ustaxcourt.gov">'
                                        "dawson.support@ustaxcourt.gov</a>. Include detailed "
                                        "information on how you experienced the error.",
                                        "If your deadline to file is approaching, you may mail your "
                                        "document(s) to the Court at the address below. Be sure to "
                                        "include your case docket number.<br/>"
                                        "<b>United States Tax Court</b><br/>"
                                        "<b>400 Second Street, NW</b><br/>"
                                        "<b>Washington, DC 20217</b>",
                                    ],
                                    lead="Consider the following options:",
                                ),
                                bubble_content="info",
                                helpful_information=[
                                    (
                                        "How can I access DAWSON and confirm it is working properly?",
                                        "You can access DAWSON from a computer, smartphone, or "
                                        "tablet by visiting "
                                        '<a href="https://dawson.ustaxcourt.gov/">DAWSON</a> '
                                        "directly. To check whether DAWSON is operating normally or "
                                        "to view scheduled maintenance, visit the "
                                        '<a href="https://status.ustaxcourt.gov/">system status page</a>. '
                                        'View <a href="/petitioners-help">full FAQ</a> for more details.',
                                    ),
                                ],
                            ),
                        ],
                    },
                }
            ],
        )

        if existing_page:
            existing_page.body = new_page.body
            existing_page.save_revision().publish()
        else:
            new_page = home_page.add_child(instance=new_page)
            new_page.save_revision().publish()

    def update_default_expand_collapse(self):
        existing_page = Page.objects.filter(slug=PAGE_SLUG).first()
        if existing_page:
            page = existing_page.specific
            if not isinstance(page, PetitionerExperiencePage):
                raise TypeError(
                    f"Page '{PAGE_SLUG}' must be a Petitioner Experience page."
                )

            for block in page.body.raw_data:
                if block["type"] == "detailed_timeline":
                    phase_count = 0
                    for phase in block["value"]["phases"]:
                        phase["value"]["default_to_open"] = phase_count == 0
                        phase_count = phase_count + 1
        else:
            raise Exception(
                f"Page '{PAGE_SLUG}' not found. Unable to update default expanded/collapsed state of that page."
            )

        page.save_revision().publish()

    def run(self):
        """Create the Dawson How to troubleshoot file upload errors page"""
        page = Page.objects.filter(slug=PAGE_SLUG).first()
        if page and page.has_unpublished_changes:
            logger.warning(
                f"Page '{PAGE_SLUG}' has unpublished changes; deferring initializer updates."
            )
            return 0

        created = self._run_once(CREATE_COMMAND_NAME, self.create, self._check_parent)
        updated = self._run_once(
            REMOVE_RESOURCES_COMMAND_NAME, self.remove_resource_cards
        )
        restored = self._run_once(RESTORE_BODY_COMMAND_NAME, self.restore_missing_body)
        retitled = self._run_once(HIDE_TITLE_COMMAND_NAME, self.hide_timeline_title)
        set_default_expanded_collapsed = self._run_once(
            UPDATE_DEFAULT_EXPAND_COLLAPSE_COMMAND_NAME,
            self.update_default_expand_collapse,
        )
        if not (
            created or updated or restored or retitled or set_default_expanded_collapsed
        ):
            return 0

    def _check_parent(self):
        # Check before recording the script so a missing parent page is retried
        # on the next deploy instead of being permanently marked as run.
        if not Page.objects.filter(slug="dawson-user-guides").exists():
            raise Exception(
                f"'dawson-user-guides' page not found; cannot run '{CREATE_COMMAND_NAME}'."
            )

    def _run_once(self, command_name, action, precheck=None):
        """Runs action once per environment; returns False if it already ran."""
        if ExecuteScript.command_exists(command_name):
            logger.info(f"Script '{command_name}' already exists. Skipping.")
            return False

        if precheck:
            precheck()

        script_entry = ExecuteScript.create_script(command_name)

        try:
            action()
            script_entry.execution_status = "SUCCESS"
            script_entry.execution_log = f"{command_name} completed successfully."
            script_entry.save()
        except Exception as e:
            logger.error(e)
            script_entry.execution_status = "FAILURE"
            script_entry.execution_log = f"<strong>Error:</strong> {e}"
            script_entry.save()
            raise
        return True
