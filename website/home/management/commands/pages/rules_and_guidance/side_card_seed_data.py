"""
Shared SideCard seed data for the Prepare to File and FAQs pages, which both
use the "Clerk's Office" and "Need Legal Help?" cards.
"""

import logging
import uuid

from wagtail.models import Page

from home.models import SideCard

logger = logging.getLogger(__name__)


# SideCard is an Orderable whose sort_order is NULL unless set, so rows with the
# same (NULL) value come back in whatever order the database picks. Set it
# explicitly: Helpful Links, then Clerk's Office, then Need Legal Help?.
HELPFUL_LINKS_SORT_ORDER = 0
CLERKS_OFFICE_SORT_ORDER = 1
NEED_LEGAL_HELP_SORT_ORDER = 2


def add_clerks_office_side_card(initializer, page):
    SideCard.objects.create(
        page=page,
        sort_order=CLERKS_OFFICE_SORT_ORDER,
        header_title="Clerk's Office",
        introductory_text="<p>For questions about filing a petition</p>",
        color="blue",
        link_display_style="contact",
        links=[
            {
                "type": "side_card_link",
                "value": {
                    "icon": "mail",
                    "text": "dawson.support@ustaxcourt.gov",
                    "url": [
                        {
                            "type": "email",
                            "value": "dawson.support@ustaxcourt.gov",
                            "id": str(uuid.uuid4()),
                        }
                    ],
                    "style": "primary",
                },
                "id": str(uuid.uuid4()),
            },
            {
                "type": "side_card_link",
                "value": {
                    "icon": "call",
                    "text": "(202) 521-0700",
                    "helper_text": "Mon - Fri, 8am - 4:30pm ET",
                    "url": [
                        {
                            "type": "phone",
                            "value": "(202) 521-0700",
                            "id": str(uuid.uuid4()),
                        }
                    ],
                    "style": "primary",
                },
                "id": str(uuid.uuid4()),
            },
        ],
    )


def add_need_legal_help_side_card(initializer, page):
    litc_page = Page.objects.filter(slug="clinics-and-pro-bono-programs").first()
    if litc_page:
        litc_url_block = [
            {"type": "internal_page", "value": litc_page.pk, "id": str(uuid.uuid4())}
        ]
    else:
        logger.warning(
            "'clinics-and-pro-bono-programs' page not found - falling back to "
            "the public IRS LITC directory for the 'Need Legal Help?' side card."
        )
        litc_url_block = [
            {
                "type": "external_url",
                "value": "https://www.taxpayeradvocate.irs.gov/litc/",
                "id": str(uuid.uuid4()),
            }
        ]

    SideCard.objects.create(
        page=page,
        sort_order=NEED_LEGAL_HELP_SORT_ORDER,
        header_title="Need Legal Help?",
        introductory_text=(
            "<p>Low Income Taxpayer Clinics (LITCs) provide free or low-cost "
            "representation and tax advice. You may qualify based on income.</p>"
        ),
        color="navy",
        link_display_style="button",
        links=[
            {
                "type": "side_card_link",
                "value": {
                    "icon": "open_in_new",
                    "icon_location": "before",
                    "text": "Find an LITC Near You",
                    "url": litc_url_block,
                    "style": "inverted-primary",
                },
                "id": str(uuid.uuid4()),
            },
        ],
    )


def build_rules_link(rules_page):
    """The "Tax Court Rules" entry for the Helpful Links card (WAG-1465)."""
    return {
        "type": "side_card_link",
        "value": {
            "text": "Tax Court Rules",
            "url": [
                {
                    "type": "internal_page",
                    "value": rules_page.pk,
                    "id": str(uuid.uuid4()),
                }
            ],
            "style": "primary",
        },
        "id": str(uuid.uuid4()),
    }


def add_helpful_links_side_card(initializer, page):
    """
    "Helpful Links" only appears on the FAQs mockup, not Prepare to File.

    The exact target pages weren't specified in the ticket/mockups beyond
    the link labels - guessing at the closest existing pages
    (dawson-user-guides / dawson-faqs-training-and-support) for now; revisit
    once real targets are confirmed.
    """
    user_guides_page = Page.objects.filter(slug="dawson-user-guides").first()
    training_page = Page.objects.filter(slug="dawson-faqs-training-and-support").first()
    rules_page = Page.objects.filter(slug="rules").first()

    links = []
    if user_guides_page:
        links.append(
            {
                "type": "side_card_link",
                "value": {
                    "text": "DAWSON Petitioner Electronic Filing Instructions",
                    "url": [
                        {
                            "type": "internal_page",
                            "value": user_guides_page.pk,
                            "id": str(uuid.uuid4()),
                        }
                    ],
                    "style": "primary",
                },
                "id": str(uuid.uuid4()),
            }
        )
    if training_page:
        links.append(
            {
                "type": "side_card_link",
                "value": {
                    "text": "DAWSON Petitioner Training Video",
                    "url": [
                        {
                            "type": "internal_page",
                            "value": training_page.pk,
                            "id": str(uuid.uuid4()),
                        }
                    ],
                    "style": "primary",
                },
                "id": str(uuid.uuid4()),
            }
        )

    # Sits under the training video link.
    if rules_page:
        links.append(build_rules_link(rules_page))

    if not links:
        logger.warning(
            "Neither 'dawson-user-guides' nor "
            "'dawson-faqs-training-and-support' pages were found - skipping "
            "the 'Helpful Links' side card."
        )
        return

    SideCard.objects.create(
        page=page,
        sort_order=HELPFUL_LINKS_SORT_ORDER,
        header_title="Helpful Links",
        color="blue",
        link_display_style="plain_links",
        links=links,
    )
