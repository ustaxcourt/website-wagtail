import json
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.http import HttpRequest, HttpResponse
from django.template.response import TemplateResponse
from django.utils.html import strip_tags
from django.utils.text import slugify

from wagtail.models import Page
from wagtail.blocks import StreamValue
from wagtail.contrib.search_promotions.models import Query, SearchPromotion
from wagtail.rich_text import RichText

from home.models.pages.fragment_redirect import FragmentRedirectPage
from home.models.snippets.judges import JudgeProfile
from django.db.models import Q

from search.dawson import is_docket_number
from search.dawson_client import get_case_record, get_environment_specific_dawson_url
from search.models.definitionsQuery import DefinitionsQuery

# from search.models import DefinitionsQuery

SEARCH_EXCLUSION_PAGES = ["Press Releases & News"]

# All docket-number-shaped searches roll up into a single line item on the
# Wagtail search-terms report, rather than one row per unique docket number.
DOCKET_NUMBER_SEARCH_REPORT_LABEL = "Docket Number Search"


def extract_text_from_streamfield(stream_value, max_length=300):
    """
    Recursively extract text from a StreamField value.
    """
    if not stream_value:
        return ""
    text = []
    for block in stream_value:
        value = block.value
        if block.block_type == "questionanswers":
            # EnhancedStandardPage wraps its list in a struct; the raw HTML page doesn't
            questions = value["questions"] if isinstance(value, dict) else value
            for qa in questions:
                if isinstance(qa, dict):
                    if "question" in qa:
                        text.append(qa["question"])
                    if "answer" in qa:
                        if isinstance(qa["answer"], str):
                            text.append(qa["answer"])
                        elif (
                            isinstance(qa["answer"], dict)
                            and "rich_text" in qa["answer"]
                        ):
                            text.append(str(qa["answer"]["rich_text"].source))
                        elif hasattr(qa["answer"], "source"):
                            text.append(str(qa["answer"].source))
        elif hasattr(value, "stream_data") or hasattr(
            value, "blocks"
        ):  # Nested StreamBlock
            text.append(extract_text_from_streamfield(value, max_length))
        elif hasattr(value, "source"):  # RichTextBlock
            text.append(str(value.source))
        elif isinstance(value, str):
            text.append(value)
        elif isinstance(value, dict):
            for k, v in value.items():
                if (
                    hasattr(v, "stream_data")
                    or hasattr(v, "blocks")
                    or isinstance(v, list)
                ):
                    text.append(extract_text_from_streamfield(v, max_length))
                elif isinstance(v, str):
                    text.append(v)
        elif isinstance(value, list):
            text.append(extract_text_from_streamfield(value, max_length))
    combined = strip_tags(" ".join(text))
    return combined[:max_length]


def get_search_snippet(page):
    """
    Get a search snippet from a page's content, prioritizing search_description.
    """

    # Try getting the specific version of the page
    specific_page = page.specific

    # 1️⃣ Prioritize the meta description if present
    if getattr(specific_page, "search_description", None):
        return strip_tags(specific_page.search_description)
    # Fallback logic

    if hasattr(specific_page, "body"):
        body = getattr(specific_page, "body")

        if hasattr(specific_page, "release_entries"):
            return strip_tags(specific_page.release_entries)
        elif isinstance(body, StreamValue):
            return extract_text_from_streamfield(body)
        elif hasattr(body, "stream_data") or hasattr(body, "blocks"):
            return extract_text_from_streamfield(body)
        elif isinstance(body, str):
            return strip_tags(body)[:300]

    if hasattr(specific_page, "intro"):
        return strip_tags(getattr(specific_page, "intro"))[:300]
    return ""


def search(request):
    search_query = request.GET.get("query", None)
    page = request.GET.get("page", 1)

    docket_match = None
    display_docket_callout = False

    # Search
    if search_query:
        search_results = Page.objects.live().search(search_query)
        judge_results = JudgeProfile.objects.filter(live=True).filter(
            Q(first_name__icontains=search_query)
            | Q(last_name__icontains=search_query)
            | Q(display_name__icontains=search_query)
            | Q(bio__icontains=search_query)
            | Q(chambers_telephone__icontains=search_query)
        )
        query = Query.get(search_query)
        query.add_hit()

        # DAWSON docket number detection: search terms that conform to (or
        # look like an attempt at) a USTC docket number get DAWSON case
        # results layered on top of the Wagtail search results above.
        docket_case_record = None
        docket_match = is_docket_number(search_query)
        display_docket_callout = bool(docket_match and not docket_match.is_valid)
        if docket_match is not None:
            Query.get(DOCKET_NUMBER_SEARCH_REPORT_LABEL).add_hit()
            if docket_match.is_valid:
                # An API error or not-found result degrades to
                # docket_case_record staying None, i.e. "no results found"
                # for the DAWSON portion of the page per the AC.
                docket_case_record = get_case_record(docket_match.docket_number)

        # Get search promotions
        search_promotions = SearchPromotion.objects.filter(query=query).select_related(
            "page"
        )

        # Filter out excluded pages and add search snippets to page results
        # Also, prepare a set of promoted page IDs for efficient lookup
        promoted_page_ids = {p.page.id for p in search_promotions if p.page}

        redirect_page_ids = set(
            FragmentRedirectPage.objects.values_list("pk", flat=True)
        )
        filtered_search_results = []
        for result in search_results:
            if (
                result.title not in SEARCH_EXCLUSION_PAGES
                and result.pk not in redirect_page_ids
            ):
                # Add search snippet
                result.search_snippet = get_search_snippet(result)
                filtered_search_results.append(result)
        search_results = filtered_search_results

        # Handle duplicate pages between promotions and organic results
        # Iterate through search promotions to update descriptions and mark duplicates
        for promotion in search_promotions:
            if promotion.page:  # Ensure it's a page promotion
                # Check if this promoted page also exists in the organic search results
                for organic_result in search_results:
                    if organic_result.pk == promotion.page.pk:
                        # If a duplicate is found, copy the organic result's snippet to the promotion's description
                        # and mark the organic result for removal.
                        if (
                            hasattr(organic_result, "search_snippet")
                            and organic_result.search_snippet
                        ):
                            promotion.description = organic_result.search_snippet
                        break

        # Remove duplicate pages from search_results that are already in search_promotions
        search_results = [
            result for result in search_results if result.pk not in promoted_page_ids
        ]

        # Convert judge results to a compatible format
        for judge in judge_results:
            # Create a mock page-like object for the judge
            judge_page = type(
                "JudgePage",
                (),
                {
                    "title": judge.display_name
                    or f"{judge.first_name} {judge.last_name}",
                    "search_snippet": f"Judge {judge.display_name or f'{judge.first_name} {judge.last_name}'}",
                    "url": f"/judges/{judge.id}/{slugify(judge.last_name)}/",
                },
            )
            search_results.append(judge_page)

        # Surface the DAWSON case record as a search result (rather than a
        # separate context value) so it's included in pagination and the
        # "Found X results" count instead of that count needing separate
        # adjustment.
        if docket_case_record is not None:
            docket_result = type(
                "DawsonDocketResult",
                (),
                {
                    "title": f"Docket No. {docket_case_record.docket_number} — {docket_case_record.case_caption}",
                    "search_snippet": (
                        "This case record is available in DAWSON, the "
                        "Court’s docket and case management system."
                    ),
                    "url": docket_case_record.dawson_url,
                    "docket_number": docket_case_record.docket_number,
                    "case_caption": docket_case_record.case_caption,
                    "filing_date": docket_case_record.filing_date,
                },
            )
            search_results.insert(0, docket_result)
    else:
        search_results = Page.objects.none()
        search_promotions = (
            SearchPromotion.objects.none()
        )  # Initialize even if no query

    # Pagination
    paginator = Paginator(search_results, 10)
    try:
        search_results = paginator.page(page)
    except PageNotAnInteger:
        search_results = paginator.page(1)
    except EmptyPage:
        search_results = paginator.page(paginator.num_pages)

    return TemplateResponse(
        request,
        "search/search.html",
        {
            "search_query": search_query,
            "search_results": search_results,
            "search_promotions": search_promotions,  # Pass promotions to the template
            "docket_match": docket_match,
            "display_docket_callout": display_docket_callout,
            "callout_block": {
                "type": "callout",
                "value": {
                    "heading": "Looking for a docket number?",
                    # callout_block.html already wraps this value in its own
                    # <p>, so this must not contain block-level <p> tags of
                    # its own (that would produce invalid nested <p>
                    # elements). <br> separates the informational lines
                    # instead, and the DAWSON link is right-aligned via a
                    # block-level span (see .right-aligned in
                    # callout_block.html) rather than a nested <p>.
                    "text": RichText(
                        f"Docket numbers must be entered in the format <b>123-19</b>.<br><br>"
                        f"<b>Example</b>: “Docket Number 123-19”, “Docket No. 123-19”, or “123-19”<br><br>"
                        f'<span class="right-aligned"><a class="dawson-search-link" href="{get_environment_specific_dawson_url()}" target="_blank" rel="noopener noreferrer">Search DAWSON’s Docket Records<span class="launch-icon" aria-hidden="true"></span></a></span>'
                    ),
                    "callout_type": "warning",
                },
            },
        },
    )


def definitions_search(request: HttpRequest):
    data = json.loads(request.body)

    search_query = data.get("definitions-query", "error_A")

    the_search_term = search_query

    query = DefinitionsQuery.get(the_search_term)

    query.add_hit()

    return HttpResponse(status=200, content="")
