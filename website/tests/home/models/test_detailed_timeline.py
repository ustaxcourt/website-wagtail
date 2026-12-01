from types import SimpleNamespace

import pytest
from bs4 import BeautifulSoup
from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
import re

from django.test import TestCase, RequestFactory, override_settings
from wagtail.models import Locale, Page, Site

from home.models.custom_blocks.detailed_timeline import DetailedTimelineBlock
from home.models.pages.enhanced_standard import EnhancedStandardPage


@pytest.mark.parametrize(
    "slug",
    [
        "dawson-how-to-e-file-a-petition",
        "petitioners-timeline",
    ],
)
def test_timeline_introduction_is_preserved(slug):
    block = DetailedTimelineBlock()
    value = block.to_python(
        {
            "title": "Timeline",
            "show_title": False,
            "introduction": "<p>Existing introductory text.</p>",
            "phases": [],
        }
    )

    html = render_to_string(
        "detailed_timeline.html",
        {
            "page": SimpleNamespace(slug=slug),
            "block": SimpleNamespace(id="test-timeline", value=value),
        },
    )

    assert "Existing introductory text." in html
    assert "detailed-timeline-expand-button" in html
    assert "detailed-timeline-print-button" in html


@pytest.mark.parametrize("show_title,heading_level", [(False, 2), (True, 3)])
def test_timeline_heading_hierarchy(show_title, heading_level):
    value = DetailedTimelineBlock().to_python(
        {
            "title": "Timeline title",
            "show_title": show_title,
            "warning_callout": {
                "heading": "Important Reminder",
                "text": "<p>File only once.</p>",
            },
            "phases": [
                {"type": "phase", "value": {"title": "Gather documents"}},
                {"type": "phase", "value": {"title": "File petition"}},
            ],
        }
    )

    html = render_to_string(
        "detailed_timeline.html",
        {"block": SimpleNamespace(id="heading-test", value=value)},
    )

    assert ("<h2>Timeline title</h2>" in html) is show_title
    phase_headings = re.findall(
        r'<h([23]) class="detailed-timeline-accordion-title[^"]*">.*?</h\1>',
        html,
        re.DOTALL,
    )
    assert phase_headings == [str(heading_level)] * 2
    assert (
        f'<h{heading_level} class="detailed-timeline-warning-heading">'
        f"Important Reminder</h{heading_level}>"
    ) in html


@override_settings(
    GITHUB_SHA="test1234567",
    STATICFILES_STORAGE="django.contrib.staticfiles.storage.StaticFilesStorage",
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
)
class DetailedTimelineRenderTest(TestCase):
    """Verify that an EnhancedStandardPage with a detailed timeline renders without error."""

    def page_setup(self, show_bubble_line_numbers, first_phase_bubble_content="number"):
        self.factory = RequestFactory()

        Locale.objects.get_or_create(language_code="en")

        root_page = Page.objects.filter(depth=1).first()
        if root_page is None:
            root_page = Page.add_root(title="Root", slug="root")

        home_page = Page(title="Home", slug="home-detailed-timeline-test")
        root_page.add_child(instance=home_page)

        Site.objects.get_or_create(
            hostname="localhost",
            defaults={"root_page": home_page, "is_default_site": True},
        )

        _petitioner_prepare_to_file_url = ""
        _petitioner_help_url = ""
        _petitioner_forms_url = ""
        _rule37_doc_url = ""
        _rule143_doc_url = ""
        _rule162_doc_url = ""

        self.page = EnhancedStandardPage(
            title="Detailed Timeline Test Page",
            slug="detailed-timeline-test-page",
            body=[
                {
                    "type": "detailed_timeline",
                    "value": {
                        "title": "United States Tax Court Case Timeline",
                        "show_numbers_in_bubbles": show_bubble_line_numbers,
                        "introduction": '<p data-block-key="lamyb">Please note: The timeline of every court case is different. This is a general timeline to help you<br/>understand the lifecycle of a case and should not be used for planning purposes.</p>',
                        "phases": [
                            {
                                "type": "phase",
                                "value": {
                                    "title": "Receive an IRS Notice",
                                    "bubble_content": first_phase_bubble_content,
                                    "date_range": "Day 0",
                                    "instructions": '<p data-block-key="7qeva">You receive an IRS Notice.</p><ul><li data-block-key="2f120">Note the deadline on the notice - this is your starting point.</li><li data-block-key="d1h80">Do not ignore this notice.</li></ul>',
                                    "your_tasks": [
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Review your Notice carefully.</p>',
                                                "subtext": '<p data-block-key="7tw0u">Note the date and amounts listed on the notice.</p>',
                                            },
                                            "id": "ab246cb9-c514-4cb0-bedd-855f70644732",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Calculate your deadline (No later than 11:59 pm Eastern Time on the last date to file).</p>',
                                                "subtext": '<p data-block-key="7tw0u">Mark this date on your calendar - It generally cannot be extended.</p>',
                                            },
                                            "id": "49bb3d8b-910e-450c-8864-0d154cfb415a",
                                        },
                                    ],
                                    "helpful_information": [
                                        {
                                            "type": "item",
                                            "value": {
                                                "icon": "outbound",
                                                "information": f'<p data-block-key="8x988">Prepare documents using the <a href="{_petitioner_prepare_to_file_url}"><b>pre-filing checklist</b></a> before getting started in DAWSON.</p>',
                                                "information_subtext": "",
                                            },
                                            "id": "7bca949f-9af8-4e6e-8f37-eb7cd9101dc1",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "icon": "help",
                                                "information": '<p data-block-key="8x988">Can I represent myself?</p>',
                                                "information_subtext": f'<p data-block-key="rrk5u">You can represent yourself or get help with your case. View <a href="{_petitioner_help_url}">full FAQ</a> for more details.</p>',
                                            },
                                            "id": "645cb15d-8ae1-4c31-b3da-c45eb02290c9",
                                        },
                                    ],
                                },
                                "id": "b4941d41-ab20-4e73-9ea6-66e6a22001fb",
                            },
                            {
                                "type": "phase",
                                "value": {
                                    "title": "File Your Petition",
                                    "date_range": "Day 0-Deadline",
                                    "instructions": '<p data-block-key="y4e6l">Review the deadlines on any notices or other correspondence. You must file your petition with the United States Tax Court by the deadline.</p><ul><li data-block-key="6gu4c">File electronically via DAWSON or by mail to the United States Tax Court (United States Tax Court, 400 Second St. NW Washington, DC 20217).</li><li data-block-key="fcj3q">Pay the $60 filing fee (or request fee waiver if you qualify).</li><li data-block-key="5deul"> In most cases, the United States Tax Court must receive your petition no later than 11:59 pm Eastern Time on the last date to file.</li><li data-block-key="edgto">Need help? Low Income Taxpayer Clinics (LITCs) provide free or low-cost representation and tax advice. You may qualify based on income.</li></ul>',
                                    "your_tasks": [
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Determine if you would like to elect small tax case status.</p>',
                                                "subtext": '<p data-block-key="7tw0u">Deficiency disputes $50,000 or less per year are eligible.</p>',
                                            },
                                            "id": "3e35c1a1-b320-4727-81be-1a7977eb5eac",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Complete the Petition form using <a href="https://dawson.ustaxcourt.gov/">dawson.ustaxcourt.gov</a> petition generator.</p>',
                                                "subtext": f'<p data-block-key="7tw0u">Otherwise download petition form 2 from <a href="{_petitioner_forms_url}">our Forms page</a>.</p>',
                                            },
                                            "id": "55ed77fc-61be-49e0-bef4-ec1712dccbb7",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Download and complete the Taxpayer Identification Number (STIN) form.</p>',
                                                "subtext": "",
                                            },
                                            "id": "52840bf2-46a4-45b0-b9da-6d1df571e0c0",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Complete the Corporate Disclosure Statement form ONLY if you are filing on behalf of a company.</p>',
                                                "subtext": f'<p data-block-key="7tw0u">Download from <a href="{_petitioner_forms_url}">our Forms page</a>.</p>',
                                            },
                                            "id": "5e5f60d1-0222-4c55-8250-5151c2a1523d",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Save a copy of your IRS Notice.</p>',
                                                "subtext": '<p data-block-key="7tw0u">You will need to upload it to DAWSON and later on during the process.</p>',
                                            },
                                            "id": "8b9e11a9-2276-4f5f-b33c-36c6bf33a1ff",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">File petition via DAWSON or mail.</p>',
                                                "subtext": '<p data-block-key="7tw0u">In most cases, the United States Tax Court must receive your petition no later than 11:59 pm Eastern Time on the last date to file.</p>',
                                            },
                                            "id": "20d2273e-cf55-4c31-bb21-106c4276b07a",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Pay the $60 filing fee.</p>',
                                                "subtext": '<p data-block-key="7tw0u">Fee waiver may be available for demonstrated financial hardship once a petition is filed. Payment is due once you receive your docket number. E-filers receive their docket number immediately, while people who file by mail will receive it by mail.</p>',
                                            },
                                            "id": "d5ca7ea0-5258-486e-8088-3b18826ce1de",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Keep proof of filing/mailing.</p>',
                                                "subtext": '<p data-block-key="7tw0u">Receipt or certified mail tracking.</p>',
                                            },
                                            "id": "58b175ec-cc9f-4cf8-bf54-f185e6a67a90",
                                        },
                                    ],
                                    "helpful_information": [],
                                },
                                "id": "36557146-a5db-462b-9955-a436cd87d486",
                            },
                            {
                                "type": "phase",
                                "value": {
                                    "title": "IRS Files Answer",
                                    "date_range": "Up To 60 Days After the Petition is Filed",
                                    "instructions": f'<p data-block-key="k0m49">The IRS responds to your “Petition” with an “Answer.”</p><ul><li data-block-key="en9kt">IRS has 60 days to respond. You may need to file a reply if there are affirmative allegations made in the Answer (<a href="{_rule37_doc_url}">Rule 37</a>).</li><li data-block-key="29g5r">Review the IRS answer carefully. The answer will tell you the name and phone number of the IRS lawyer assigned to your case.</li></ul>',
                                    "your_tasks": [],
                                    "helpful_information": [
                                        {
                                            "type": "item",
                                            "value": {
                                                "icon": "outbound",
                                                "information": '<p data-block-key="8x988">What is an Answer?</p>',
                                                "information_subtext": "",
                                            },
                                            "id": "c580b26a-44e8-4267-986b-13db49a5dad0",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "icon": "outbound",
                                                "information": '<p data-block-key="8x988">How can I check on the status of my case? </p>',
                                                "information_subtext": "",
                                            },
                                            "id": "f20f7982-acca-4077-8047-1ed42634c55a",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "icon": "help",
                                                "information": '<p data-block-key="8x988">Who can I contact if I have questions? </p>',
                                                "information_subtext": "",
                                            },
                                            "id": "e4b8e5eb-2200-40e9-ba93-849d624b4919",
                                        },
                                    ],
                                },
                                "id": "96ce579b-89c6-4b01-9013-e33a079314dc",
                            },
                            {
                                "type": "phase",
                                "value": {
                                    "title": "Trial Date is Scheduled",
                                    "date_range": "6-13 Months",
                                    "instructions": '<ul><li data-block-key="whj1m">It could be several months before your trial is scheduled.</li><li data-block-key="9gv8b">You will be notified approximately 5 months before trial date.</li></ul>',
                                    "your_tasks": [],
                                    "helpful_information": [],
                                },
                                "id": "c711466a-53f8-4deb-aa63-a0edb2b05cb2",
                            },
                            {
                                "type": "phase",
                                "value": {
                                    "title": "Discovery & Discussion",
                                    "date_range": "",  # "4-12 Months", #Removed to test that this date range does not appear now that date_range is optional
                                    "instructions": '<p data-block-key="5t5z1">Exchange information and documents with the IRS.</p><ul><li data-block-key="aekn5">Exchange documents and supporting materials.</li><li data-block-key="38ts4">Participate in discussions about your case with the IRS.</li><li data-block-key="4e0df">Cases may be set for trial or motion during this time.</li></ul>',
                                    "your_tasks": [
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Respond to all court deadlines.</p>',
                                                "subtext": '<p data-block-key="7tw0u">Including orders for status reports and to participate in conference calls. </p>',
                                            },
                                            "id": "37ddca32-14b5-48cd-863d-43f51be394ad",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Participate in discussions with the IRS.</p>',
                                                "subtext": '<p data-block-key="7tw0u">Many cases settle before trial.</p>',
                                            },
                                            "id": "39c020dd-f507-4c1a-ba6f-3a96a0d88589",
                                        },
                                    ],
                                    "helpful_information": [],
                                },
                                "id": "90c53c79-43a6-45d7-b384-a067bc4355e3",
                            },
                            {
                                "type": "phase",
                                "value": {
                                    "title": "Trial Preparation",
                                    "date_range": "2-4 Months Before Trial",
                                    "instructions": '<p data-block-key="zq81q">Prepare for trial if your case doesn\'t settle.</p><ul><li data-block-key="8eh1q">Finalize witness list.</li><li data-block-key="bu5u0">Prepare exhibits and stipulations.</li><li data-block-key="50qsa">Review trial procedures.</li><li data-block-key="cludo">Submit Pre-Trial Memorandum.</li></ul>',
                                    "your_tasks": [
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Gather all relevant documents.</p>',
                                                "subtext": '<p data-block-key="7tw0u">Tax returns, receipts, prior correspondence with IRS.</p>',
                                            },
                                            "id": "aafffc52-4101-484e-9037-ffd886977834",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Organize evidence to support your position.</p>',
                                                "subtext": '<p data-block-key="7tw0u">Documents, receipts, bank statements, etc. Make sure you have copies for yourself, the IRS, and the Judge.</p>',
                                            },
                                            "id": "3213a259-bd28-4ae2-87a7-5198104d0f5e",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Prepare witness list if applicable.</p>',
                                                "subtext": '<p data-block-key="7tw0u">Consider identifying potential witnesses (including yourself) who could provide testimony in support of your case.</p>',
                                            },
                                            "id": "8e4cd5b1-f39d-4e5e-9224-387d03627f08",
                                        },
                                        {
                                            "type": "item",
                                            "value": {
                                                "text": '<p data-block-key="l4ngx">Prepare for trial if case has not settled.</p>',
                                                "subtext": '<p data-block-key="7tw0u">Pre-trial memorandum, exhibits, etc.</p>',
                                            },
                                            "id": "d3e16464-1209-4a07-af02-31d10c489a7a",
                                        },
                                    ],
                                    "helpful_information": [],
                                },
                                "id": "92fbd6bf-b338-4993-a5e7-ddffe874c42b",
                            },
                            {
                                "type": "phase",
                                "value": {
                                    "title": "Trial",
                                    "date_range": "12-24+ Months After Filing",
                                    "instructions": f'<p data-block-key="x2hae">Present your case before a United States Tax Court judge.</p><ul><li data-block-key="933h0">Trial held in person or remotely. The United States Tax Court Rules and the <a href="{_rule143_doc_url}">rules of evidence</a> apply either way.</li><li data-block-key="dhe25">Present evidence and witnesses.</li><li data-block-key="ddceg">The judge may not issue a decision right away. You will receive a copy when the judge issues a decision in your case.</li></ul>',
                                    "your_tasks": [],
                                    "helpful_information": [],
                                },
                                "id": "49330a63-e33a-4028-9104-32063c7541c0",
                            },
                            {
                                "type": "phase",
                                "value": {
                                    "title": "Decision",
                                    "date_range": "6-12+ Months After Trial",
                                    "instructions": f'<p data-block-key="49sn9">US Tax Court decision.</p><ul><li data-block-key="d03o0">Any motion to vacate or revise a decision should be filed within 30 days (See <a href="{_rule162_doc_url}">Rule 162</a>). The United States Tax Court may allow more time.</li></ul>',
                                    "your_tasks": [],
                                    "helpful_information": [],
                                },
                                "id": "6c4a7579-026c-444a-ae78-41d71ce33e7a",
                            },
                        ],
                    },
                    "id": "b050e963-8231-4c33-817c-101d50838d56",
                },
            ],
        )
        home_page.add_child(instance=self.page)

    def test_page_with_detailed_timeline_renders_successfully(self):
        self.page_setup(False)
        # def test_page_with_detailed_timeline_renders_successfully(self):
        #     self.page_setup(False)
        """Page with a detailed timeline in body must return HTTP 200."""
        request = self.factory.get(self.page.url)
        request.site = Site.objects.get(is_default_site=True)
        response = self.page.serve(request)
        rendered = response.render()
        self.assertEqual(rendered.status_code, 200)

    def test_detailed_timeline_content_without_bubble_line_numbers_appears_in_response(
        self,
    ):
        self.page_setup(False)
        """Accordion title must appear in the rendered HTML."""
        request = self.factory.get(self.page.url)
        request.site = Site.objects.get(is_default_site=True)
        response = self.page.serve(request)
        rendered = response.render()
        content = rendered.content.decode()
        self.assertIn("United States Tax Court Case Timeline", content)
        self.assertNotIn('class="detailed-timeline-warning"', content)
        self.assertIn("Please note:", content)
        self.assertIn("Receive an IRS Notice", content)
        self.assertIn("Day 0", content)
        self.assertIn("File Your Petition", content)
        self.assertIn("Day 0-Deadline", content)
        self.assertIn("IRS Files Answer", content)
        self.assertIn("Up To 60 Days After the Petition is Filed", content)
        self.assertIn("Trial Date is Scheduled", content)
        self.assertIn("6-13 Months", content)
        self.assertIn("Discovery &amp; Discussion", content)
        self.assertNotIn("4-12 Months", content)
        self.assertIn("Trial Preparation", content)
        self.assertIn("2-4 Months Before Trial", content)
        self.assertIn("Trial", content)
        self.assertIn("12-24+ Months After Filing", content)
        self.assertIn("Decision", content)
        self.assertIn("6-12+ Months After Trial", content)
        self.assertIn(
            "checkbox-92fbd6bf-b338-4993-a5e7-ddffe874c42b-1", content
        )  # Checking for id of first task in Trial Preparation phase
        self.assertIn(
            "Can I represent myself?", content
        )  # Checking for information text in second Helpful Information item in Receive an IRS Notice phase
        self.assertIn(
            "You can represent yourself or", content
        )  # Checking for information subtext in second Helpful Information item in Receive an IRS Notice phase
        self.assertNotIn(
            "bubble-number", content
        )  # Validate that bubble numbers are not shown when show_numbers_in_bubbles is False

    def test_detailed_timeline_content_with_bubble_line_numbers_appears_in_response(
        self,
    ):
        self.page_setup(True)
        """Accordion title must appear in the rendered HTML."""
        request = self.factory.get(self.page.url)
        request.site = Site.objects.get(is_default_site=True)
        response = self.page.serve(request)
        rendered = response.render()
        content = rendered.content.decode()
        self.assertIn("United States Tax Court Case Timeline", content)
        self.assertIn("Please note:", content)
        self.assertIn("Receive an IRS Notice", content)
        self.assertIn("Day 0", content)
        self.assertIn("File Your Petition", content)
        self.assertIn("Day 0-Deadline", content)
        self.assertIn("IRS Files Answer", content)
        self.assertIn("Up To 60 Days After the Petition is Filed", content)
        self.assertIn("Trial Date is Scheduled", content)
        self.assertIn("6-13 Months", content)
        self.assertIn("Discovery &amp; Discussion", content)
        self.assertNotIn("4-12 Months", content)
        self.assertIn("Trial Preparation", content)
        self.assertIn("2-4 Months Before Trial", content)
        self.assertIn("Trial", content)
        self.assertIn("12-24+ Months After Filing", content)
        self.assertIn("Decision", content)
        self.assertIn("6-12+ Months After Trial", content)
        self.assertIn(
            "checkbox-92fbd6bf-b338-4993-a5e7-ddffe874c42b-1", content
        )  # Checking for id of first task in Trial Preparation phase
        self.assertIn(
            "Can I represent myself?", content
        )  # Checking for information text in second Helpful Information item in Receive an IRS Notice phase
        self.assertIn(
            "You can represent yourself or", content
        )  # Checking for information subtext in second Helpful Information item in Receive an IRS Notice phase
        self.assertIn(
            "bubble-number", content
        )  # Validate that bubble numbers are not shown when show_numbers_in_bubbles is False

    def test_detailed_timeline_info_icon_overrides_bubble_number(self):
        """A phase with bubble_content "info" gets bubble-info instead of bubble-number."""
        self.page_setup(True, first_phase_bubble_content="info")
        request = self.factory.get(self.page.url)
        request.site = Site.objects.get(is_default_site=True)
        response = self.page.serve(request)
        content = response.render().content.decode()

        phase_classes = re.findall(
            r'class="(detailed-timeline-phase bubble-circle[^"]*)"', content
        )
        self.assertGreater(len(phase_classes), 1)
        first_phase_classes = phase_classes[0].split()
        self.assertIn("bubble-info", first_phase_classes)
        self.assertNotIn("bubble-number", first_phase_classes)
        for classes in phase_classes[1:]:
            self.assertIn("bubble-number", classes.split())
            self.assertNotIn("bubble-info", classes.split())

    def _first_phase_classes(self, first_phase_bubble_content):
        self.page_setup(True, first_phase_bubble_content=first_phase_bubble_content)
        request = self.factory.get(self.page.url)
        request.site = Site.objects.get(is_default_site=True)
        content = self.page.serve(request).render().content.decode()
        phase_classes = re.findall(
            r'class="(detailed-timeline-phase bubble-circle[^"]*)"', content
        )
        return phase_classes[0].split()

    def test_bubble_content_scale_gets_bubble_scale_class(self):
        classes = self._first_phase_classes("scale")
        self.assertIn("bubble-scale", classes)
        self.assertNotIn("bubble-number", classes)

    def test_bubble_content_user_gets_bubble_user_class(self):
        classes = self._first_phase_classes("user")
        self.assertIn("bubble-user", classes)
        self.assertNotIn("bubble-number", classes)

    def test_bubble_content_number_gets_bubble_number_class(self):
        self.assertIn("bubble-number", self._first_phase_classes("number"))

    def test_detailed_timeline_has_expand_and_print_controls(self):
        self.page_setup(False)
        request = self.factory.get(self.page.url)
        request.site = Site.objects.get(is_default_site=True)
        response = self.page.serve(request)
        content = response.render().content.decode()

        self.assertIn("Expand All", content)

        print_button = BeautifulSoup(content, "html.parser").select_one(
            "button.detailed-timeline-print-button"
        )
        self.assertIsNotNone(print_button)
        self.assertEqual(print_button.get_text(strip=True), "Print")

        self.assertIn("css/includes/timeline.css", content)
        self.assertIn("js/detailed_timeline.js", content)


def test_warning_callout_can_be_empty():
    warning_block = DetailedTimelineBlock().child_blocks["warning_callout"]

    value = warning_block.to_python({"heading": "", "text": ""})
    cleaned = warning_block.clean(value)

    assert not cleaned["heading"]
    assert not cleaned["text"]


@pytest.mark.parametrize(
    "warning",
    [
        {"heading": "Reminder", "text": ""},
        {"heading": "", "text": "<p>Important information.</p>"},
    ],
)
def test_partial_warning_callout_is_invalid(warning):
    warning_block = DetailedTimelineBlock().child_blocks["warning_callout"]

    with pytest.raises(ValidationError):
        warning_block.clean(warning_block.to_python(warning))


def test_populated_warning_callout_is_valid():
    warning_block = DetailedTimelineBlock().child_blocks["warning_callout"]

    cleaned = warning_block.clean(
        warning_block.to_python(
            {"heading": "Reminder", "text": "<p>Important information.</p>"}
        )
    )

    assert cleaned["heading"] == "Reminder"
    assert cleaned["text"]


def test_bubble_content_defaults_to_number():
    block = DetailedTimelineBlock()
    phase_block = block.child_blocks["phases"].child_blocks["phase"]
    assert phase_block.child_blocks["bubble_content"].get_default() == "number"
    assert "show_info_icon" not in phase_block.child_blocks
