from django.shortcuts import render

from home.models.snippets.fragment_redirect import (
    FragmentRedirect,
    normalize_old_path,
)


class FragmentRedirectMiddleware:
    """
    Serve the fragment redirect interstitial for paths that would otherwise 404.

    Like Wagtail's RedirectMiddleware, this only acts on a 404, so a page that is
    still published at the old path always wins. List it before RedirectMiddleware:
    responses pass back up the list, so a Wagtail redirect at the same path turns
    the 404 into a 301/302 before this one sees it, and wins too.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code != 404 or request.method not in ("GET", "HEAD"):
            return response

        path = normalize_old_path(request.path)
        redirect = (
            FragmentRedirect.objects.filter(old_path__iexact=path)
            .select_related("fallback_page")
            .prefetch_related("rules__target_page")
            .first()
        )
        if redirect is None:
            return response

        fallback_url = redirect.fallback_url(request)
        return render(
            request,
            "fragment_redirect.html",
            {
                "fallback_url": fallback_url,
                "fallback_absolute_url": (
                    request.build_absolute_uri(fallback_url) if fallback_url else None
                ),
                "fallback_title": (
                    redirect.fallback_page.title if redirect.fallback_page else ""
                ),
                "rule_links": redirect.rule_links(request),
                "redirect_data": {
                    "fallback": fallback_url,
                    "rules": redirect.rule_urls(request),
                },
            },
        )
