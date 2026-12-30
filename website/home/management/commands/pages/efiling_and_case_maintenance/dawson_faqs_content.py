"""
Questions and answers for the DAWSON FAQs page (WEB-14).

Wording comes from the "Dawson FAQ Final Draft" document. Question order, tags
and Helpful Resources come from the "DAWSON FAQ Landing Page" Figma frame. The
cost question was added after the mockup, so it sits last. Anchors are link
targets, so don't rename them.
"""

DAWSON_APP_URL = "https://dawson.ustaxcourt.gov"
DAWSON_LOG_IN_URL = "https://app.dawson.ustaxcourt.gov/login"
SUPPORT_LINK = (
    '<a href="mailto:dawson.support@ustaxcourt.gov">dawson.support@ustaxcourt.gov</a>'
)

# Helpful Resources keys, resolved by the page initializer.
LOG_IN = "log-in"
USER_GUIDE = "user-guide"
FILING_INSTRUCTIONS = "filing-instructions"
TRAINING_VIDEO = "training-video"
STATUS_PAGE = "status-page"
PAY_GOV = "pay-gov"
ACROBAT = "acrobat"
DOCUSIGN = "docusign"
RULE_23 = "rule-23"
RULE_33B = "rule-33b"
MOTIONS_GUIDANCE = "motions-guidance"
UPLOAD_GUIDE = "upload-guide"
SEARCH_ORDERS = "search-orders"
SEARCH_OPINIONS = "search-opinions"

GETTING_STARTED_RESOURCES = [LOG_IN, USER_GUIDE, FILING_INSTRUCTIONS, TRAINING_VIDEO]
SEARCH_RESOURCES = [SEARCH_ORDERS, SEARCH_OPINIONS]

FILTER_TAGS = [
    ("getting-started", "Getting Started"),
    ("account-management", "Account Management"),
    ("admissions-practitioner-accounts", "Admissions & Practitioner Accounts"),
    ("filing-fees", "Filing & Fees"),
    ("case-types-document-handling", "Case Types & Document Handling"),
    ("electronic-filing", "Electronic Filing"),
    ("public-access-searching", "Public Access & Searching"),
    ("troubleshooting-support", "Troubleshooting & Support"),
]

# (FilterTag slug, anchor, question, answer HTML, Helpful Resources keys)
QUESTIONS = [
    (
        "getting-started",
        "what-is-dawson",
        "What is DAWSON?",
        "<p>DAWSON is the United States Tax Court's electronic filing and case management system. You can use DAWSON to start a case, file documents, view case information, and manage your case online. The Court also uses DAWSON to send notices and make case information available electronically.</p>",
        GETTING_STARTED_RESOURCES,
    ),
    (
        "filing-fees",
        "start-new-case",
        "Can I use DAWSON to start a new case?",
        "<p>Yes. You can file your petition online through DAWSON. Only file your petition once. If you file online, do not mail another copy. If you already mailed your petition, do not file it again in DAWSON.</p>",
        GETTING_STARTED_RESOURCES,
    ),
    (
        "getting-started",
        "access-dawson",
        "How can I access DAWSON and confirm it is working properly?",
        f'<p>You can access DAWSON from a computer, smartphone, or tablet through the United States Tax Court website or by going directly to <a href="{DAWSON_APP_URL}">DAWSON</a>. To check whether DAWSON is operating normally or to view scheduled maintenance, visit the <a href="https://status.ustaxcourt.gov">DAWSON Status page</a>.</p>',
        [LOG_IN, STATUS_PAGE],
    ),
    (
        "account-management",
        "register-dawson-account",
        "Do I need a DAWSON account?",
        f"<p>No. You can participate in your case without a DAWSON account. However, a DAWSON account allows you to view your case online, file documents electronically, and receive service of Court documents electronically. Without an account, the Court will send documents to you by mail.</p><p>If you have a Tax Court case, a DAWSON account lets you view case documents and file documents online for free. If you file your petition online, you will need to create an account before you can file. If you mailed your petition and want online access, email {SUPPORT_LINK}. Do not file another petition.</p>",
        [LOG_IN],
    ),
    (
        "troubleshooting-support",
        "upload-error",
        "Why did I receive an error when I uploaded a file in DAWSON?",
        '<p>If DAWSON shows an error when you upload a document, the most common causes are:</p><ul><li>File too large: DAWSON accepts files up to 250 MB. Split larger documents into smaller files.</li><li>Unsupported or damaged PDF: Save the document again as a PDF, use "Print to PDF," or scan it as a new PDF.</li><li>Network issue: Try uploading from a different internet connection or Wi-Fi network.</li><li>Outdated browser: Update your browser and try again.</li><li>Password-protected file: Remove password protection or security settings before uploading.</li></ul><p>See the DAWSON troubleshooting resources for additional help.</p>',
        [UPLOAD_GUIDE],
    ),
    (
        "account-management",
        "get-dawson-account",
        "How do I get a DAWSON account?",
        f"<p>If you file your petition online, you will create a DAWSON account before submitting your petition. If you mailed your petition, email {SUPPORT_LINK} to request access to your case online.</p>",
        [LOG_IN],
    ),
    (
        "filing-fees",
        "pay-filing-fee",
        "How do I pay the filing fee?",
        "<p>After you file your petition, the Court will assign a docket number to your case. You will need that docket number to pay the filing fee through Pay.gov using an accepted payment method.</p>",
        [PAY_GOV],
    ),
    (
        "getting-started",
        "technical-requirements",
        "What are the technical requirements for accessing DAWSON?",
        "<p>To use DAWSON, you only need an internet connection and a current web browser. DAWSON works with Chrome, Microsoft Edge, Firefox, and Safari. You do not need to install any software.</p>",
        [],
    ),
    (
        "account-management",
        "reset-password",
        "How do I reset my DAWSON password?",
        "<p>On the DAWSON sign-in page, click “Forgot your password?” and follow the steps to create a new password.</p><p>For more help, see the DAWSON Electronic Filing Instructions.</p>",
        [FILING_INSTRUCTIONS],
    ),
    (
        "electronic-filing",
        "digital-signatures",
        "What digital signatures are accepted in DAWSON?",
        '<p>You may:</p><ol><li>Upload documents with a handwritten signature that has been scanned into a PDF.</li><li>Sign documents using an electronic signature tool such as Adobe Acrobat or DocuSign. Be sure to remove any encryption or password protection before uploading the document into DAWSON. View the <a href="/dawson-troubleshoot-file-uploads">How to troubleshoot file upload errors</a> user guide for more.</li><li>Upload documents containing high-resolution imaged or digitized signatures in accordance with Rule 23(a)(3) of the Tax Court Rules of Practice and Procedure.</li></ol><p>Stylized signatures (for example, typing “/s/ Name” or using a cursive-style font) are acceptable only when paired with a DAWSON username and password or other authorized authentication method. Stylized signatures on paper-submitted forms are not accepted.</p><p>If another person must sign the document, that person should sign the document using one of the accepted signature methods described above before the document is uploaded to DAWSON. If you choose to auto-generate a Petition in DAWSON and your spouse has authorized you to file an electronic petition, the signature block on the petition auto-generated by DAWSON serves as your spouse\'s signature.</p>',
        [ACROBAT, DOCUSIGN, RULE_23],
    ),
    (
        "account-management",
        "change-contact-info",
        "How do I change my contact information in DAWSON?",
        "<p>To update your email address, click the Person Icon and select My Account. Changes to your email address update both your login email address and your service email address.</p>",
        [LOG_IN],
    ),
    (
        "troubleshooting-support",
        "get-help",
        "Where can I get help using DAWSON?",
        f'<p>If you need help with DAWSON, email {SUPPORT_LINK}. You can use this email address for technical support, feedback, or to report problems. Do not email documents for filing. Court staff cannot file documents for you through email.</p><p>For other questions, call the Tax Court at (202) 521-0700. Training videos, user guides, and other resources are available in the <a href="/dawson-user-guides">DAWSON Resources and Training section</a>.</p>',
        [],
    ),
    (
        "account-management",
        "additional-email",
        "Can I add an additional email address for someone else to receive a message when a document has been served in a case?",
        "<p>No. The Court serves documents only to the parties in the case or their authorized representatives using the official contact information on file.</p>",
        [],
    ),
    (
        "public-access-searching",
        "viewable-documents",
        "What documents are viewable electronically by the general public?",
        "<p>The public may view:</p><ul><li>Court opinions and orders.</li><li>Post-trial briefs electronically filed by practitioners on or after August 1, 2023.</li><li>Amicus briefs filed on or after August 1, 2023.</li><li>Stipulated decisions filed on or after August 1, 2023.</li><li>Post-trial briefs filed by self-represented petitioners are not available for public viewing.</li><li>Documents in sealed cases, and documents that have been sealed, are not available to the public.</li></ul>",
        SEARCH_RESOURCES,
    ),
    (
        "public-access-searching",
        "find-opinions-orders",
        "How do I find and share opinions and orders in DAWSON, including those released today?",
        "<p><strong>Pro Se</strong></p><p>DAWSON allows you to search for cases, orders, opinions, and Tax Court practitioners.</p><p>You can search for:</p><ul><li>Cases by docket number or party name</li><li>Orders by keyword, case name, judge, or date</li><li>Opinions by keyword, case name, judge, opinion type, or date</li><li>Tax Court practitioners by name</li></ul><p>New opinions and orders are posted to the Tax Court website on the day they are issued.</p><p>If you want to keep a copy of an order or opinion, download or save the document. DAWSON does not provide permanent links to individual orders or opinions.</p><p><strong>Practitioner</strong></p><p>Practitioners can use all DAWSON search features available to the public, such as searching for cases, orders, opinions, and practitioners. Practitioner accounts also allow searches for Tax Court practitioners by Tax Court Bar number in addition to name.</p>",
        SEARCH_RESOURCES,
    ),
    (
        "case-types-document-handling",
        "sealed-cases",
        "How are sealed cases and sealed documents handled in DAWSON?",
        "<p>To ask the Court to seal a new case, mail your petition and a Motion to Seal. You may also ask the Court to seal a specific document. The Court will decide whether sealing is appropriate. Documents in sealed cases are not available to the public.</p>",
        [RULE_33B, MOTIONS_GUIDANCE],
    ),
    (
        "case-types-document-handling",
        "consolidated-cases",
        "How are consolidated cases handled in DAWSON?",
        "<p>If the Court consolidates your cases, DAWSON allows certain documents to be filed in multiple cases at the same time. Some documents must still be filed separately in each case. See the User Guides for details.</p>",
        [USER_GUIDE],
    ),
    (
        "admissions-practitioner-accounts",
        "practitioner-account-required",
        "Am I required to have a DAWSON account, and how do I register for one?",
        "<p>Practitioners admitted to practice before the United States Tax Court generally must use DAWSON for electronic filing and service. New practitioners receive a DAWSON account when admitted to the Tax Court Bar.</p>",
        [LOG_IN],
    ),
    (
        "admissions-practitioner-accounts",
        "practitioner-need-account",
        "Do I need a DAWSON account?",
        "<p>Yes. Practitioners admitted to practice before the Court are generally required to file documents and receive service electronically through DAWSON.</p>",
        [LOG_IN],
    ),
    (
        "admissions-practitioner-accounts",
        "practitioner-get-account",
        "How do I get a DAWSON account?",
        f"<p>The Court provides a DAWSON account when you are admitted to practice and assigned a Tax Court Bar number. If you need assistance accessing your account, contact {SUPPORT_LINK}.</p>",
        [LOG_IN],
    ),
    (
        "admissions-practitioner-accounts",
        "practitioner-contact-info",
        "How do I change my contact information in DAWSON?",
        "<p>To update your email address, click the Person Icon and select My Account. Changes to your email address update both your login email address and your service email address.</p>",
        [LOG_IN],
    ),
    (
        "admissions-practitioner-accounts",
        "change-firm-name",
        "Can I change my firm name?",
        f"<p>Yes. Contact {SUPPORT_LINK} for assistance with updating your firm name.</p>",
        [],
    ),
    (
        "getting-started",
        "cost",
        "How much does it cost to use DAWSON?",
        "<p>DAWSON is free to use. If you are a party in a Tax Court case, you may view and download documents in your case at no cost. Members of the public may also view certain publicly available documents without paying a fee.</p>",
        [],
    ),
]
