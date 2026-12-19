import logging
import uuid
from urllib.parse import urljoin

from django.conf import settings
from wagtail.documents.models import Document
from wagtail.images.models import Image
from wagtail.models import Page

from home.management.commands.pages.page_initializer import PageInitializer
from home.models.pages.petitioner_experience import PetitionerExperiencePage
from home.models.utils.execute_script import ExecuteScript
from search.dawson_client import get_environment_specific_dawson_url

logger = logging.getLogger(__name__)


class DawsonHowToEfilePetitionPageInitializer(PageInitializer):
    SLUG = "dawson-how-to-e-file-a-petition"
    TITLE = "How to e-file a petition"
    SCRIPT_NAME = "WAG-1450: Populate e-file petition guide timeline and instructions"
    RESOURCE_SCRIPT_NAME = "WAG-1485: Add related resources to How to e-file a petition"
    UPDATE_DEFAULT_EXPAND_COLLAPSE_SCRIPT_NAME = "WAG-1508: Update initial expanded/collapsed state for 'How to e-file a petition'"
    INFO_ICON_SCRIPT_NAME = "WAG-1485: Fix e-file resource info icon rendering"
    BREADCRUMB_TITLE = "DAWSON User Guides & Electronic Filing Instructions"
    ELECTRONICALLY_FILE_SCRIPT_NAME = (
        "WAG-1485: Update content in phase 4 of How to e-file a petition"
    )

    DOCUMENT_FILENAMES = {
        "corporate_disclosure": "Corporate_Disclosure_Statement_Form.pdf",
        "petition": "Petition_Simplified_Form_2.pdf",
        "stin": "Form_4_Statement_of_Taxpayer_Identification_Number.pdf",
        "fee_waiver": "Application_for_Waiver_of_Filing_Fee.pdf",
        "training_guide": "DAWSON_Petitioner_Training_Guide.pdf",
        "training_video": "GMT20201013-122947_Jessica-Ma_1600x900.mp4",
    }

    IMAGE_FILENAMES = {
        "Start A Case": "start-a-case.jpg",
        "Create A Case Process": "create-a-case-process.jpg",
        "Petition Submitted": "petition-submitted.jpg",
    }

    RESOURCE_CARDS = [
        (
            "DAWSON",
            "DAWSON_icon.svg",
            "external_url",
            get_environment_specific_dawson_url(),
        ),
        (
            "DAWSON Help",
            "DAWSON_icon.svg",
            "page",
            "dawson",
        ),
        (
            "DAWSON Self-Represented (Pro se) Electronic Filing Instructions",
            "PDF_icon.svg",
            "document",
            "DAWSON_Petitioner_Training_Guide.pdf",
        ),
        (
            "DAWSON Practitioner Electronic Filing Instructions",
            "PDF_icon.svg",
            "document",
            "DAWSON_Practitioner_Training_Guide.pdf",
        ),
        (
            "DAWSON Training Video: Petitioners",
            "videocam-icon.svg",
            "document",
            "petitioners-how-to-efile-a-petition-in-dawson.mp4",
        ),
        (
            "Filing Checklist - Pro se",
            "material_info_symbol_fill.svg",
            "page",
            "petitioners-prepare-to-file",
        ),
    ]

    def create(self):
        home_page = Page.objects.get(slug="home")
        self.create_page_info(home_page)

    def build_resource_cards(self):
        icon_filenames = dict.fromkeys(icon for _, icon, _, _ in self.RESOURCE_CARDS)
        icons = {
            filename: self.load_document_from_documents_dir(
                subdirectory=None,
                filename=filename,
                title=filename,
            )
            for filename in icon_filenames
        }
        tiles = []
        for title, icon_filename, target_type, target in self.RESOURCE_CARDS:
            if target_type == "document":
                link_type = "external_url"
                link_value = urljoin(
                    getattr(settings, "BASE_URL", ""),
                    self.get_document_url(target),
                )
            elif target_type == "external_url":
                link_type = "external_url"
                link_value = target
            else:
                target_page = Page.objects.filter(slug=target).first()
                if target_page is None:
                    raise Page.DoesNotExist(
                        f"Page '{target}' not found for resource card '{title}'."
                    )
                link_type = "related_page"
                link_value = target_page.pk

            tiles.append(
                {
                    "type": "item",
                    "value": {
                        "title": title,
                        "description": "",
                        "icon": {"svg_file": icons[icon_filename].pk},
                        "content_alignment": "left",
                        "link": [
                            {
                                "type": link_type,
                                "value": link_value,
                                "id": str(uuid.uuid4()),
                            }
                        ],
                    },
                    "id": str(uuid.uuid4()),
                }
            )

        return [
            {
                "type": "quick_access_tiles",
                "value": {
                    "tiles_hover_enabled": True,
                    "icon_position": "desktop_top_mobile_left",
                    "tiles": tiles,
                },
                "id": str(uuid.uuid4()),
            }
        ]

    def add_resource_cards(self):
        page = PetitionerExperiencePage.objects.filter(slug=self.SLUG).first()
        if page is None:
            raise Page.DoesNotExist(
                f"Page '{self.SLUG}' not found; cannot add resource cards."
            )
        if page.has_resource_tiles:
            logger.info("Resource cards already exist on '%s'.", self.TITLE)
            return

        page.resource_cards = self.build_resource_cards()
        page.save_revision().publish()

    def update_resource_card_info_icons(self):
        page = PetitionerExperiencePage.objects.filter(slug=self.SLUG).first()
        if page is None:
            raise Page.DoesNotExist(
                f"Page '{self.SLUG}' not found; cannot update resource card icons."
            )

        icon = self.load_document_from_documents_dir(
            subdirectory=None,
            filename="material_info_symbol_fill.svg",
            title="material_info_symbol_fill.svg",
        )
        resource_cards = page.resource_cards.get_prep_value()
        updated = False
        for resource_block in resource_cards:
            for tile in resource_block["value"].get("tiles", []):
                if (
                    tile["value"]["title"]
                    in {
                        "DAWSON User Guides",
                        "Filing Checklist - Pro se",
                    }
                    and tile["value"]["icon"]["svg_file"] != icon.pk
                ):
                    tile["value"]["icon"]["svg_file"] = icon.pk
                    updated = True

        if updated:
            page.resource_cards = resource_cards
            page.save_revision().publish()

    def update_phases(self):
        page = PetitionerExperiencePage.objects.filter(slug=self.SLUG).first()
        if page is None:
            raise Page.DoesNotExist(
                f"Page '{self.SLUG}' not found; cannot update resource card icons."
            )

        updated = False
        body = page.body.get_prep_value()
        for body_item in body:
            if body_item["type"] == "detailed_timeline":
                body_item["value"] = self.build_timeline()
                updated = True

        if updated:
            page.body = body
            page.save_revision().publish()

    def get_page_url(self, slug):
        page = Page.objects.filter(slug=slug).first()
        return page.url if page else f"/{slug}/"

    def get_document_url(self, filename):
        document = Document.objects.filter(title=filename).first()
        if document is None:
            document = self.load_document_from_documents_dir(
                subdirectory=None,
                filename=filename,
                title=filename,
            )
        return document.url

    def get_image_id(self, imagename, filename):
        image = Image.objects.filter(title=imagename).first()
        if image is None:
            image = self.load_image_from_images_dir(
                subdirectory="dawson",
                filename=filename,
                title=imagename,
            )
        return image.pk

    @staticmethod
    def _resource_link(title, url):
        return f'<p><a href="{url}">{title}</a></p>'

    @staticmethod
    def _faq(question, answer, faq_url):
        return {
            "icon": "help",
            "information": f"<p>{question}</p>",
            "information_subtext": (
                f'<p>{answer} View <a href="{faq_url}">full FAQ</a> for more details.</p>'
            ),
        }

    def build_phases(self):
        document_urls = {
            key: self.get_document_url(filename)
            for key, filename in self.DOCUMENT_FILENAMES.items()
        }
        image_ids = {
            titlename: self.get_image_id(titlename, filename)
            for titlename, filename in self.IMAGE_FILENAMES.items()
        }
        page_urls = {
            "dawson": get_environment_specific_dawson_url(),
            "faq": self.get_page_url("petitioners-help"),
            "filing_checklist": self.get_page_url("petitioners-prepare-to-file"),
            "rules": self.get_page_url("rules"),
            "fees": self.get_page_url("fees-and-charges"),
            "user_guides": self.get_page_url("dawson-user-guides"),
        }
        faq_url = page_urls["faq"]

        phases = [
            {
                "type": "phase",
                "value": {
                    "title": "Before You Electronically File a Petition",
                    "default_to_open": True,
                    "bubble_content": "number",
                    "instructions": (
                        "<p>Before starting the e-filing process, please review the helpful tips provided below. They will instruct you in what is needed and how to go about filing your petition electronically in DAWSON (Docket Access Within and Secure Online Network), the Court's electronic filing and case management system. For more detailed instructions, "
                        f'refer to the <a href="{document_urls["training_guide"]}">DAWSON Electronic Filing Instructions</a>.</p>'
                        "<p><b>Complete the Petition</b></p>"
                        "<ol>"
                        "<li>This is the document that explains why you disagree with the Internal Revenue Service (IRS). There are three methods to file the Petition:"
                        "<ol>"
                        "<li>Answer some questions online and have DAWSON create a Petition document for filing with the Court.</li>"
                        f'<li>Complete and upload the Court\'s <a href="{document_urls["petition"]}">standard Petition form</a>.</li>'
                        f'<li>Upload your own Petition that complies with the requirements of the <a href="{page_urls["rules"]}">Tax Court Rules of Practice and Procedure</a>.<br/></li>'
                        "</ol>"
                        "</li>"
                        "<li>If you choose to upload a Petition:"
                        "<ol>"
                        "<li>Do NOT put your Social Security number, Taxpayer ID number, or Employee ID number on the Petition.</li>"
                        "<li>Do NOT attach any other documents (such as tax returns, copies of receipts, or other types of evidence) to your Petition.</li>"
                        "<li>Do NOT include names of minor children or financial account numbers.</li>"
                        "</ol>"
                        "</li>"
                        "</ol>"
                        f'<p>If you are filing on behalf of a business (this includes a corporation, partnership, or LLC), complete and upload the <a href="{document_urls["corporate_disclosure"]}">Corporate Disclosure Statement (Form 6)</a>.</p>'
                        "<p><b>Upload IRS Notice(s)</b></p>"
                        "<p>If you received one or more Notices from the IRS:</p>"
                        "<ol>"
                        "<li>You will be asked to upload a PDF of the notice(s) if you received one.</li>"
                        "<li>Remove or block out (redact) Social Security Numbers (SSN), Taxpayer Identification Numbers (TIN), or Employer Identification Numbers (EIN) on a COPY of the IRS notice(s) or in a manner that does not permanently alter the original IRS notice(s).</li>"
                        "<li>The notice(s) will be part of the case record.</li>"
                        "</ol>"
                        "<p><b>Confirm Your Identity</b></p>"
                        "<ol>"
                        "<li>You'll be asked to complete and upload a Statement of Taxpayer Identification Number (STIN) form. This document is sent to the IRS to help them identify you, but it's never visible as part of the case record. This is the only document that should contain your Social Security Number (SSN), Taxpayer Identification Number (TIN), or Employer Identification Number (EIN).</li>"
                        f'<li>Download and complete the <a href="{document_urls["stin"]}">Statement of Taxpayer Identification Number</a>.</li>'
                        "</ol>"
                        "<p><b>Pay the $60 Filing Fee</b></p>"
                        "<ol>"
                        "<li>After you submit your case, you'll be asked to pay a $60 filing fee.</li>"
                        "<li>You may pay online or mail a check/money order.</li>"
                        "</ol>"
                        "<p><b>File once. Do NOT file a petition both electronically and by mail.</b></p>"
                    ),
                    "your_tasks": [],
                    "helpful_information": [
                        self._faq(
                            "What documents should not be attached to my petition?",
                            "Do not attach tax returns, receipts, or other evidence to your petition.",
                            faq_url,
                        ),
                    ],
                },
            },
            {
                "type": "phase",
                "value": {
                    "title": "Create a DAWSON Account",
                    "default_to_open": False,
                    "bubble_content": "number",
                    "instructions": (
                        "<p>To file electronically, first create a DAWSON account and verify your email address. Individuals representing themselves should create an account.</p>"
                        f'<p>To file a case on behalf of another taxpayer, you must be authorized in this Court as provided by the <a href="{page_urls["rules"]}">Tax Court Rules '
                        "of Practice and Procedure</a>. Enrolled agents, certified public accountants, and powers of attorney who are not admitted to practice before the Court may "
                        "not file a petition on someone else's behalf or represent a taxpayer in a case. For additional information refer to "
                        f'the <a href="{document_urls["training_guide"]}">DAWSON Electronic Filing Instructions</a>. For additional questions, contact DAWSON '
                        'support: <a href="mailto:dawson.support@ustaxcourt.gov">dawson.support@ustaxcourt.gov</a> </p>'
                        "<ol>"
                        f'<li>Go to <a href="{page_urls["dawson"]}">DAWSON</a>.</li>'
                        "<li>Select <b>Create Account</b>.</li>"
                        "<li>Follow the prompts to create your account.</li>"
                        "</ol>"
                    ),
                    "your_tasks": [],
                    "helpful_information": [
                        self._faq(
                            "What is DAWSON?",
                            "DAWSON is the United States Tax Court's online electronic filing and case management system. You can start a case, file documents, view case information, and manage your case online.",
                            faq_url,
                        ),
                        self._faq(
                            "Do I need a DAWSON account?",
                            "Yes, if you want to file your petition electronically. A DAWSON account also allows you to view your case online and receive Court documents electronically.",
                            faq_url,
                        ),
                    ],
                },
            },
            {
                "type": "phase",
                "value": {
                    "title": "Start Your Case and File Your Petition",
                    "default_to_open": False,
                    "bubble_content": "number",
                    "instructions": (
                        "<p>Once you have created your account, you can file the petition electronically in DAWSON. Select Create a Case.</p>"
                        "<ul>"
                        "<li>Review the information provided in the <b>How to Create a Case</b> section.</li>"
                        "<li>Select the <b>I'm Ready to Start</b> button at the bottom of the page.</li>"
                        "</ul>"
                        f'<embed embedtype="image" format="fullwidth" id="{image_ids["Start A Case"]}" alt="Start A Case"/>'
                        "<p>Follow the prompts. There will be 7 steps to complete the Create a Case Process. All fields are required unless noted as optional.</p>"
                        f'<embed embedtype="image" format="fullwidth" id="{image_ids["Create A Case Process"]}" alt="Create A Case Process"/>'
                        "<p>Once your petition is submitted, you will be assigned a docket number and given some information about what to expect next.</p>"
                        f'<embed embedtype="image" format="fullwidth" id="{image_ids["Petition Submitted"]}" alt="Petition Submitted"/>'
                        f'<p>For more detailed information on filing a petition electronically, refer to the <a href="{document_urls["training_guide"]}">DAWSON Electronic Filing Instructions</a>.</p>'
                    ),
                    "your_tasks": [],
                    "helpful_information": [],
                },
            },
            {
                "type": "phase",
                "value": {
                    "title": "Electronically File Documents and Other Actions in DAWSON",
                    "default_to_open": False,
                    "bubble_content": "number",
                    "instructions": (
                        # "<p>After filing, use DAWSON to:</p>"
                        # "<ul><li>View case activity and documents</li>"
                        # "<li>Receive Court documents electronically</li>"
                        # "<li>Update your contact information</li>"
                        # "<li>File additional documents when required</li></ul>"
                        "<p>You will be able to log in to DAWSON at any time and view your case. "
                        "In addition, you can file other documents, update your contact information, "
                        "and view documents in your case that are filed by the Court or other parties. "
                        f'Refer to the <a href="{document_urls["training_guide"]}">DAWSON Electronic Filing Instructions</a> '
                        "for more detailed instructions.</p>"
                    ),
                    "your_tasks": [],
                    "helpful_information": [
                        self._faq(
                            "What happens after I file my petition?",
                            "The Court opens your case, assigns a docket number, and the IRS will later file an Answer. You can monitor case activity in DAWSON.",
                            faq_url,
                        ),
                        self._faq(
                            "How can I check on the status of my case?",
                            "You can check the status of your case through DAWSON, the United States Tax Court's electronic filing and case management system.",
                            faq_url,
                        ),
                        self._faq(
                            "How do I change my contact information in DAWSON?",
                            "Update your email, mailing address, or phone information through My Account within DAWSON.",
                            faq_url,
                        ),
                        self._faq(
                            "How do I file documents after my case is opened?",
                            "Log in to DAWSON and file documents electronically through your case docket.",
                            faq_url,
                        ),
                    ],
                },
            },
        ]

        return phases

    def build_timeline(self):
        phases = self.build_phases()

        return {
            "title": self.TITLE,
            "show_title": False,
            "introduction": (
                "<p>Before starting the e-filing process, review the information below. "
                "These instructions explain what is needed and how to file your petition "
                "electronically in DAWSON, the Court's electronic filing and case "
                "management system.</p>"
                "<p>A petition should only be filed once. Do not file a petition both "
                "electronically and by mail.</p>"
            ),
            "show_numbers_in_bubbles": True,
            "warning_callout": {
                "heading": "Important Reminder",
                "text": (
                    "<p>In most cases, the Court must receive your electronically filed "
                    "petition no later than 11:59 p.m. Eastern time on the last date to "
                    "file. Petitions received after this time may be untimely, and your "
                    "case may be dismissed.</p>"
                ),
            },
            "phases": phases,
        }

    def create_page_info(self, home_page):
        user_guides_page = Page.objects.filter(slug="dawson-user-guides").first()
        if user_guides_page is None:
            raise Page.DoesNotExist(
                "Create the DAWSON User Guides landing page before this user guide."
            )

        fields = {
            "seo_title": self.TITLE,
            "search_description": self.TITLE,
            "navigation_ribbon": None,
            "show_floating_definitions_button": True,
            "introductory_text": "",
            "breadcrumb": [
                {
                    "type": "breadcrumb",
                    "value": {
                        "breadcrumb_title": self.BREADCRUMB_TITLE,
                        "breadcrumb_page": [
                            {"type": "internal_page", "value": user_guides_page.id}
                        ],
                    },
                }
            ],
            "body": [{"type": "detailed_timeline", "value": self.build_timeline()}],
            "resource_cards": self.build_resource_cards(),
        }

        existing_page = Page.objects.filter(slug=self.SLUG).first()
        if existing_page:
            page = existing_page.specific
            if not isinstance(page, PetitionerExperiencePage):
                raise TypeError(
                    f"Page '{self.SLUG}' must be a Petitioner Experience page."
                )
            for field_name, value in fields.items():
                setattr(page, field_name, value)
            action = "Updated"
        else:
            page = home_page.add_child(
                instance=PetitionerExperiencePage(
                    title=self.TITLE,
                    slug=self.SLUG,
                    **fields,
                )
            )
            action = "Created"

        page.title = self.TITLE
        page.save_revision().publish()
        logger.info("%s the '%s' page.", action, self.TITLE)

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

    def _check_parent(self):
        for slug in ("dawson-user-guides", "petitioners-prepare-to-file"):
            if not Page.objects.filter(slug=slug).exists():
                raise Page.DoesNotExist(
                    f"'{slug}' page not found; cannot initialize '{self.SLUG}'."
                )

    def _check_resource_page(self):
        if not Page.objects.filter(slug=self.SLUG).exists():
            raise Page.DoesNotExist(
                f"Page '{self.SLUG}' not found; cannot add resource cards."
            )
        self._check_parent()

    def _run_once(self, command_name, action, precheck=None):
        if ExecuteScript.objects.filter(
            command_name=command_name,
            execution_type="ONETIME",
            execution_status="SUCCESS",
        ).exists():
            logger.info("Script '%s' already succeeded. Skipping.", command_name)
            return False

        if precheck:
            precheck()

        script_entry = ExecuteScript.create_script(command_name)
        try:
            action()
            script_entry.execution_status = "SUCCESS"
            script_entry.execution_log = f"{command_name} completed successfully."
            script_entry.save()
        except Exception as error:
            logger.exception("Could not run script '%s'.", command_name)
            script_entry.execution_status = "FAILURE"
            script_entry.execution_log = f"<strong>Error:</strong> {error}"
            script_entry.save()
            raise
        return True

    def run(self):
        page = Page.objects.filter(slug=self.SLUG).first()
        if page is not None and page.has_unpublished_changes:
            logger.warning(
                "Page '%s' has unpublished changes; deferring initializer updates.",
                self.SLUG,
            )
            return 0

        created = self._run_once(self.SCRIPT_NAME, self.create, self._check_parent)
        resources = self._run_once(
            self.RESOURCE_SCRIPT_NAME,
            self.add_resource_cards,
            self._check_resource_page,
        )
        info_icon = self._run_once(
            self.INFO_ICON_SCRIPT_NAME,
            self.update_resource_card_info_icons,
            self._check_resource_page,
        )
        electronically_file = self._run_once(
            self.ELECTRONICALLY_FILE_SCRIPT_NAME,
            self.update_phases,
            self._check_resource_page,
        )
        update_default_expand_collapse_state = self._run_once(
            self.UPDATE_DEFAULT_EXPAND_COLLAPSE_SCRIPT_NAME,
            self.update_default_expand_collapse,
            self._check_resource_page,
        )
        if not (
            created
            or resources
            or info_icon
            or electronically_file
            or update_default_expand_collapse_state
        ):
            return 0


DawsonHowToEfilePetition = DawsonHowToEfilePetitionPageInitializer
