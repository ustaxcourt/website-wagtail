from .case_procedure_page import CaseProcedurePageInitializer
from .administrative_orders_page import AdministrativeOrdersPageInitializer
from .clinics_pro_bono_page import ClinicsProBonoProgramsPageInitializer
from .getting_ready_page import GettingReadyPageInitializer
from .guidence_for_petitioners import GuidenceForPetitionersPageInitializer
from .guidence_for_practitioners_page import GuidenceForPractitionersPageInitializer
from .petitioners_about_page import PetitionersAboutInitializer
from .petitioners_after_trial_page import PetitionersAfterTrialInitializer
from .petitioners_before_trial_page import PetitionersBeforeTrialInitializer
from .petitioners_during_page import PetitionersDuringPageInitializer
from .petitioners_start_page import PetitionersStartPageInitializer
from .remote_basics import RemoteBasicsPageInitializer
from .remote_proceedings_page import RemoteProceedingsPageInitializer
from .remote_proceedings_calendar_page import RemoteProceedingsCalendarPageInitializer
from .zoomgov_proceedings_page import ZoomgovProceedingPageInitializer
from .judicial_conduct_and_disability_procedures_page import (
    JudicialConductAndDisabilityProceduresPageInitializer,
)
from .jcdp_orders_issued_page import JCDPOrdersIssuedStartPageInitializer
from .notices_of_rule_amendments_page import (
    NoticesOfRuleAmendmentsPageInitializer,
)
from .rules_page import RulesPageInitializer
from .clinics_academic_page import ClinicsAcademicPageInitializer
from .clinics_academic_non_law_school_page import (
    ClinicsAcademicNonLawSchoolPageInitializer,
)
from .clinics_nonacademic_page import ClinicsNonAcademicPageInitializer
from .clinics_calendar_call_page import ClinicsCalendarCallPageInitializer
from .clinics_chief_counsel_page import ClinicsChiefCounselPageInitializer
from .comments_and_suggestions_page import CommentsAndSuggestionsPageInitializer
from .petitioners_guidance import PetitionersGuidancePageInitializer
from .petitioners_timeline import PetitionersTimelinePageInitializer
from .petitioners_prepare_to_file import PetitionersPrepareToFilePageInitializer
from .petitioners_forms import PetitionersFormsPageInitializer
from .petitioners_help import PetitionersHelpPageInitializer
from .petitioners_help_rules_link import (
    PetitionersHelpRulesLinkUpdater as PetitionersHelpRulesLinkUpdater,
)
from .petitioners_definitions_button import (
    PetitionersDefinitionsButtonUpdater as PetitionersDefinitionsButtonUpdater,
)
from .petitioners_prepare_to_file_efile_link import (
    PetitionersPrepareToFileEfileLinkUpdater as PetitionersPrepareToFileEfileLinkUpdater,
)
from .side_card_sort_order_updater import (
    SideCardSortOrderUpdater as SideCardSortOrderUpdater,
)
from .dawson_faq_fragment_redirects import (
    DawsonFaqFragmentRedirectsSeeder as DawsonFaqFragmentRedirectsSeeder,
)
from .dawson_how_to_efile_petition import (
    DawsonHowToEfilePetition as DawsonHowToEfilePetition,
)
from .dawson_how_to_pay_filing_fee import (
    DawsonHowToPayFilingFee as DawsonHowToPayFilingFee,
)
from .dawson_troubleshoot_file_uploads import (
    DawsonTroubleshootFileUploads as DawsonTroubleshootFileUploads,
)
from .dawson_how_to_search_for_a_case import (
    DawsonHowToSearchForACase as DawsonHowToSearchForACase,
)
from .dawson_how_to_search_for_an_order import (
    DawsonHowToSearchForAnOrder as DawsonHowToSearchForAnOrder,
)
from .dawson_how_to_search_for_an_opinion import (
    DawsonHowToSearchForAnOpinion as DawsonHowToSearchForAnOpinion,
)
from .dawson_how_to_update_contact_info import (
    DawsonHowToUpdateContactInfo as DawsonHowToUpdateContactInfo,
)
from .dawson_how_to_view_dashboard import (
    DawsonHowToViewDashboard as DawsonHowToViewDashboard,
)

rules_and_guidance_pages_to_initialize = [
    # TOP LEVEL PAGES. Order matters.
    RemoteProceedingsPageInitializer,
    RemoteProceedingsCalendarPageInitializer,
    AdministrativeOrdersPageInitializer,
    RulesPageInitializer,
    GuidenceForPetitionersPageInitializer,
    ClinicsProBonoProgramsPageInitializer,
    GuidenceForPractitionersPageInitializer,
    # NON-TOP LEVEL PAGES. Order does not matter.
    PetitionersStartPageInitializer,
    PetitionersAboutInitializer,
    PetitionersDuringPageInitializer,
    PetitionersBeforeTrialInitializer,
    PetitionersAfterTrialInitializer,
    RemoteBasicsPageInitializer,
    ZoomgovProceedingPageInitializer,
    GettingReadyPageInitializer,
    JudicialConductAndDisabilityProceduresPageInitializer,
    ClinicsAcademicPageInitializer,
    ClinicsAcademicNonLawSchoolPageInitializer,
    ClinicsNonAcademicPageInitializer,
    ClinicsCalendarCallPageInitializer,
    ClinicsChiefCounselPageInitializer,
    NoticesOfRuleAmendmentsPageInitializer,
    CaseProcedurePageInitializer,
    JCDPOrdersIssuedStartPageInitializer,
    CommentsAndSuggestionsPageInitializer,
    PetitionersGuidancePageInitializer,
    PetitionersTimelinePageInitializer,
    PetitionersPrepareToFilePageInitializer,
    PetitionersFormsPageInitializer,
    PetitionersHelpPageInitializer,
]
