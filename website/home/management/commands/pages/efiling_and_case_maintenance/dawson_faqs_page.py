import logging
import uuid
from urllib.parse import urljoin

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from wagtail.models import Page

from home.management.commands.pages.efiling_and_case_maintenance import (
    dawson_faqs_content as content,
)
from home.management.commands.pages.page_initializer import PageInitializer
from home.management.commands.pages.rules_and_guidance.side_card_seed_data import (
    add_clerks_office_side_card,
    add_need_legal_help_side_card,
)
from home.models import (
    FAQFilterTag,
    IconCategories,
    PetitionerExperiencePage,
)
from home.models.utils.execute_script import ExecuteScript

logger = logging.getLogger(__name__)

SLUG = "dawson-faqs"
TITLE = "Frequently Asked Questions About DAWSON"
INTRODUCTION = (
    "Find answers to common questions about filing and managing a case in the "
    "United States Tax Court. Browse frequently asked questions about petitions, "
    "DAWSON, case procedures, hearings, deadlines, and other Court processes."
)

PRACTITIONER_GUIDE = "DAWSON_Practitioner_Training_Guide.pdf"
PETITIONER_GUIDE = "DAWSON_Petitioner_Training_Guide.pdf"
PUBLIC_GUIDE = "DAWSON_Public_Training_Guide.pdf"
PETITIONER_VIDEO = "petitioners-how-to-efile-a-petition-in-dawson.mp4"
PARTIES_VIDEO = "efiling_in_consolidated_cases.mp4"

PDF_ICON = "PDF_icon.svg"
VIDEO_ICON = "videocam-icon.svg"

# (title, icon file, file) for the Resources cards beside the questions. These
# are the same cards the DAWSON User Guides page uses.
DOCUMENT_CARDS = [
    (
        "DAWSON Practitioner Electronic Filing Instructions",
        PDF_ICON,
        PRACTITIONER_GUIDE,
    ),
    (
        "DAWSON Self-Represented (Pro se) Electronic Filing Instructions",
        PDF_ICON,
        PETITIONER_GUIDE,
    ),
    ("DAWSON Public Training Guide", PDF_ICON, PUBLIC_GUIDE),
    ("DAWSON Training Video: Petitioners", VIDEO_ICON, PETITIONER_VIDEO),
    ("DAWSON Training Video: Parties", VIDEO_ICON, PARTIES_VIDEO),
]


class DawsonFaqsPageInitializer(PageInitializer):
    COMMAND_NAME = "WEB-14: Create the DAWSON FAQs page"

    def __init__(self):
        super().__init__()
        self.documents = {}
        self.icons = {}

    @staticmethod
    def _document_filenames():
        return [filename for _, _, filename in DOCUMENT_CARDS]

    def create(self):
        if Page.objects.filter(slug=SLUG).exists():
            logger.info(f"- {TITLE} page already exists.")
            return

        logger.info(f"Creating the '{TITLE}' page.")
        self._ensure_filter_tags()
        self.documents = {
            filename: self.load_document_from_documents_dir(
                subdirectory=None, filename=filename, title=filename
            )
            for filename in self._document_filenames()
        }
        self.icons = {
            filename: self.load_document_from_documents_dir(
                subdirectory=None, filename=filename, title=filename
            )
            for filename in (PDF_ICON, VIDEO_ICON)
        }

        home_page = Page.objects.get(slug="home")
        page = home_page.add_child(
            instance=PetitionerExperiencePage(
                title=TITLE,
                slug=SLUG,
                seo_title=TITLE,
                search_description=TITLE,
                introductory_text=INTRODUCTION,
                body=self.build_body(),
                resource_cards=self.build_resource_cards(),
            )
        )
        add_clerks_office_side_card(self, page)
        add_need_legal_help_side_card(self, page)

        # SideCards are stored in revision content, so publish after adding them.
        page.save_revision().publish()
        logger.info(f"Created the '{TITLE}' page.")

    def _ensure_filter_tags(self):
        """A data migration seeds these; this covers tags removed since then."""
        now = timezone.now()
        for slug, name in content.FILTER_TAGS:
            FAQFilterTag.objects.get_or_create(
                slug=slug,
                defaults={
                    "name": name,
                    "live": True,
                    "first_published_at": now,
                    "last_published_at": now,
                },
            )

    def _resources(self):
        """Every Helpful Resources link, keyed as in dawson_faqs_content."""

        def link(title, icon, url="", document=None, video=None):
            return {
                "title": title,
                "icon": icon,
                "url": url,
                "document": document,
                "video": video,
                "text_only": False,
            }

        external = IconCategories.OPEN_IN_NEW
        pdf = IconCategories.PDF
        search = IconCategories.SEARCH
        return {
            content.LOG_IN: link("DAWSON Log In", external, content.DAWSON_LOG_IN_URL),
            content.USER_GUIDE: link("DAWSON User Guide", pdf, "/dawson-user-guides"),
            content.FILING_INSTRUCTIONS: link(
                "DAWSON Petitioner Electronic Filing Instructions",
                pdf,
                document=self.documents[PETITIONER_GUIDE].pk,
            ),
            content.TRAINING_VIDEO: link(
                "DAWSON Petitioner Training Video",
                IconCategories.VIDEO,
                video=self.documents[PETITIONER_VIDEO].pk,
            ),
            content.STATUS_PAGE: link(
                "DAWSON Status Page", external, "https://status.ustaxcourt.gov"
            ),
            content.PAY_GOV: link(
                "Pay.gov", external, "https://www.pay.gov/public/home"
            ),
            content.ACROBAT: link(
                "Adobe Acrobat", external, "https://www.adobe.com/acrobat.html"
            ),
            content.DOCUSIGN: link("DocuSign", external, "https://www.docusign.com"),
            content.RULE_23: link(
                "Rule 23(a)(3)",
                pdf,
                "https://ustaxcourt.gov/files/documents/rule-23.pdf",
            ),
            content.RULE_33B: link(
                "Tax Court Rule 33(b)",
                pdf,
                "https://ustaxcourt.gov/files/documents/rule-33.pdf",
            ),
            content.MOTIONS_GUIDANCE: link(
                "Motions guidance",
                external,
                "https://www.irs.gov/irm/part35/irm_35-003-001",
            ),
            content.UPLOAD_GUIDE: link(
                "DAWSON Troubleshooting File Uploads User Guide",
                pdf,
                "/dawson-troubleshoot-file-uploads",
            ),
            content.SEARCH_ORDERS: link(
                "Search for Orders", search, content.DAWSON_APP_URL
            ),
            content.SEARCH_OPINIONS: link(
                "Search for Opinions", search, content.DAWSON_APP_URL
            ),
        }

    def build_body(self):
        resources = self._resources()
        questions = [
            {
                "question": question,
                "answer": answer,
                "anchortag": anchor,
                "filtertag": tag,
                "helpful_resources": [
                    {"type": "item", "value": resources[key], "id": str(uuid.uuid4())}
                    for key in keys
                ],
            }
            for tag, anchor, question, answer, keys in content.QUESTIONS
        ]
        return [
            {
                "type": "questionanswers",
                "value": {
                    "display_filter_section": True,
                    "filter_order": [slug for slug, _ in content.FILTER_TAGS],
                    "questions": questions,
                },
            }
        ]

    def build_resource_cards(self):
        tiles = [
            {
                "type": "item",
                "value": {
                    "title": title,
                    "description": "",
                    "icon": {"svg_file": self.icons[icon].pk},
                    "content_alignment": "left",
                    "link": [
                        {
                            "type": "external_url",
                            "value": self._absolute_url(self.documents[filename]),
                            "id": str(uuid.uuid4()),
                        }
                    ],
                },
                "id": str(uuid.uuid4()),
            }
            for title, icon, filename in DOCUMENT_CARDS
        ]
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

    def _absolute_url(self, document):
        base_url = getattr(settings, "BASE_URL", "")
        return urljoin(base_url, document.url)

    def run(self):
        """Create the page once, without recreating it over editors' changes."""
        if ExecuteScript.command_exists(self.COMMAND_NAME):
            logger.info(f"Script '{self.COMMAND_NAME}' already exists. Skipping.")
            return 0

        with transaction.atomic():
            self.create()
            ExecuteScript.create_script(
                self.COMMAND_NAME,
                execution_status="SUCCESS",
                execution_log="DAWSON FAQs page is in place.",
            )
        return 0
