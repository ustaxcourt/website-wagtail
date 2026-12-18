"""Tests for fragment redirects: the model, the middleware and the admin views."""

import json
import re

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from wagtail.contrib.redirects.models import Redirect
from wagtail.models import Locale, Page, Site

from home.models import EnhancedStandardPage, FragmentRedirect, FragmentRedirectRule
from home.models.snippets.fragment_redirect import ANCHOR_MISSING, normalize_old_path

pytestmark = pytest.mark.django_db


@pytest.fixture
def home():
    """The default site's home page."""
    Locale.objects.get_or_create(language_code="en")
    root = Page.get_first_root_node() or Page.add_root(title="Root", slug="root")
    home = Page(title="Home", slug="home")
    root.add_child(instance=home)
    Site.objects.create(hostname="localhost", root_page=home, is_default_site=True)
    return home


def make_page(parent, slug, anchors=()):
    """A published page under ``parent`` with one FAQ question per anchor."""
    body = [
        (
            "questionanswers",
            {
                "display_filter_section": False,
                "questions": [
                    {
                        "question": f"Question {anchor}?",
                        "answer": "<p>Answer</p>",
                        "anchortag": anchor,
                        "filtertag": "",
                    }
                    for anchor in anchors
                ],
            },
        )
    ]
    page = EnhancedStandardPage(title=slug.title(), slug=slug, body=body)
    parent.add_child(instance=page)
    return page


TODAYS_ORDERS = "https://dawson.ustaxcourt.gov/todays-orders"


def make_redirect(fallback, old_path="/old-faqs", rules=(), **kwargs):
    """
    A saved redirect; ``rules`` are (fragment, target, target anchor), where the
    target is a page or an external URL string.
    """
    redirect = FragmentRedirect(old_path=old_path, fallback_page=fallback, **kwargs)
    redirect.full_clean()
    redirect.save()
    for order, (fragment, target, anchor) in enumerate(rules):
        external = isinstance(target, str)
        rule = FragmentRedirectRule(
            redirect=redirect,
            fragment=fragment,
            target_page=None if external else target,
            external_url=target if external else "",
            target_anchor=anchor,
            sort_order=order,
        )
        rule.full_clean()
        rule.save()
    return redirect


class TestNormalizeOldPath:
    @pytest.mark.parametrize(
        "value, expected",
        [
            ("/dawson-faqs-basics", "/dawson-faqs-basics"),
            ("/dawson-faqs-basics/", "/dawson-faqs-basics"),
            ("dawson-faqs-basics", "/dawson-faqs-basics"),
            (" /dawson_faqs.html ", "/dawson_faqs.html"),
            ("https://example.gov/dawson-faqs-basics/?x=1", "/dawson-faqs-basics"),
            ("", ""),
        ],
    )
    def test_matches_wagtail_redirect_paths_without_query(self, value, expected):
        assert normalize_old_path(value) == expected


class TestFragmentRedirectValidation:
    def test_valid_redirect_saves_with_normalized_path_and_anchor(self, home):
        dawson = make_page(home, "dawson", anchors=("intro",))
        redirect = make_redirect(
            dawson, old_path="dawson-faqs-basics/", fallback_anchor="#intro"
        )
        redirect.refresh_from_db()
        assert (redirect.old_path, redirect.fallback_anchor) == (
            "/dawson-faqs-basics",
            "intro",
        )

    def test_home_page_path_is_rejected(self, home):
        redirect = FragmentRedirect(old_path="/", fallback_page=home)
        with pytest.raises(ValidationError) as exc:
            redirect.full_clean()
        assert "home page" in exc.value.message_dict["old_path"][0]

    def test_path_already_used_by_a_wagtail_redirect_is_rejected(self, home):
        """Both would claim the same 404; one central place per path."""
        Redirect.objects.create(old_path="/old-faqs", redirect_link="/elsewhere")
        redirect = FragmentRedirect(old_path="/old-faqs/", fallback_page=home)
        with pytest.raises(ValidationError) as exc:
            redirect.full_clean()
        assert "already uses this path" in exc.value.message_dict["old_path"][0]

    def test_duplicate_old_path_is_rejected(self, home):
        make_redirect(home)
        duplicate = FragmentRedirect(old_path="/old-faqs", fallback_page=home)
        with pytest.raises(ValidationError) as exc:
            duplicate.full_clean()
        assert "old_path" in exc.value.message_dict

    def test_fallback_page_is_required(self, home):
        with pytest.raises(ValidationError) as exc:
            FragmentRedirect(old_path="/old-faqs").full_clean()
        assert "fallback_page" in exc.value.message_dict

    def test_fallback_anchor_missing_from_page_is_rejected(self, home):
        redirect = FragmentRedirect(
            old_path="/old-faqs", fallback_page=home, fallback_anchor="nope"
        )
        with pytest.raises(ValidationError) as exc:
            redirect.full_clean()
        assert exc.value.error_dict["fallback_anchor"][0].code == ANCHOR_MISSING


class TestFragmentRedirectRuleValidation:
    def test_valid_rule_saves_with_normalized_values(self, home):
        help_page = make_page(home, "help", anchors=("FAQ2",))
        redirect = make_redirect(home, rules=[(" #FAQS1", help_page, "#FAQ2")])
        rule = redirect.rules.get()
        assert (rule.fragment, rule.target_anchor) == ("FAQS1", "FAQ2")

    def test_spaces_in_fragment_are_rejected(self, home):
        redirect = make_redirect(home)
        rule = FragmentRedirectRule(
            redirect=redirect, fragment="has space", target_page=home
        )
        with pytest.raises(ValidationError) as exc:
            rule.full_clean()
        assert "fragment" in exc.value.message_dict

    def test_page_or_external_url_is_required(self, home):
        rule = FragmentRedirectRule(redirect=make_redirect(home), fragment="FAQS1")
        with pytest.raises(ValidationError) as exc:
            rule.full_clean()
        assert exc.value.message_dict["target_page"] == [
            "Choose a page or enter an external URL."
        ]

    def test_external_url_rule_saves_without_a_page(self, home):
        redirect = make_redirect(home, rules=[("START3", TODAYS_ORDERS, "")])
        rule = redirect.rules.get()
        assert (rule.target_page, rule.external_url) == (None, TODAYS_ORDERS)
        assert rule.target_url() == TODAYS_ORDERS

    def test_page_and_external_url_together_are_rejected(self, home):
        rule = FragmentRedirectRule(
            redirect=make_redirect(home),
            fragment="START3",
            target_page=home,
            external_url=TODAYS_ORDERS,
        )
        with pytest.raises(ValidationError) as exc:
            rule.full_clean()
        assert "not both" in exc.value.message_dict["external_url"][0]

    def test_anchor_with_external_url_is_rejected(self, home):
        """The anchor field is for page anchors; external URLs carry their own."""
        rule = FragmentRedirectRule(
            redirect=make_redirect(home),
            fragment="START3",
            external_url=TODAYS_ORDERS,
            target_anchor="top",
        )
        with pytest.raises(ValidationError) as exc:
            rule.full_clean()
        assert "end of the URL" in exc.value.message_dict["target_anchor"][0]

    def test_external_url_with_its_own_fragment_is_allowed(self, home):
        url = "https://status.ustaxcourt.gov/#incidents"
        redirect = make_redirect(home, rules=[("FAQS5", url, "")])
        assert redirect.rule_urls() == {"FAQS5": url}

    @pytest.mark.parametrize(
        "url",
        ["javascript:alert(1)", "ftp://example.gov/file", "dawson.ustaxcourt.gov"],
    )
    def test_external_url_must_be_http_or_https(self, home, url):
        """The interstitial's script navigates to this URL, so no javascript: etc."""
        rule = FragmentRedirectRule(
            redirect=make_redirect(home), fragment="START3", external_url=url
        )
        with pytest.raises(ValidationError) as exc:
            rule.full_clean()
        assert "external_url" in exc.value.message_dict

    def test_target_anchor_missing_from_page_is_rejected(self, home):
        """Flagged with a code so the test command can create it anyway."""
        help_page = make_page(home, "help", anchors=("FAQ2",))
        rule = FragmentRedirectRule(
            redirect=make_redirect(home),
            fragment="FAQS1",
            target_page=help_page,
            target_anchor="FAQ99",
        )
        with pytest.raises(ValidationError) as exc:
            rule.full_clean()
        assert exc.value.error_dict["target_anchor"][0].code == ANCHOR_MISSING

    def test_duplicate_fragment_in_one_redirect_is_rejected(self, home):
        redirect = make_redirect(home, rules=[("FAQS1", home, "")])
        duplicate = FragmentRedirectRule(
            redirect=redirect, fragment="FAQS1", target_page=home
        )
        with pytest.raises(ValidationError) as exc:
            duplicate.full_clean()
        assert "already has a rule" in str(exc.value)

    def test_same_fragment_in_different_redirects_is_allowed(self, home):
        make_redirect(home, old_path="/first", rules=[("FAQS1", home, "")])
        make_redirect(home, old_path="/second", rules=[("FAQS1", home, "")])
        assert FragmentRedirectRule.objects.filter(fragment="FAQS1").count() == 2


class TestUrlsAndProblems:
    def test_fallback_and_rule_urls_include_anchors(self, home):
        dawson = make_page(home, "dawson")
        help_page = make_page(home, "help", anchors=("FAQ2",))
        redirect = make_redirect(
            dawson,
            rules=[
                ("FAQS1", help_page, "FAQ2"),
                ("FAQS2", dawson, ""),
                ("START3", TODAYS_ORDERS, ""),
            ],
        )
        assert redirect.fallback_url() == "/dawson/"
        assert redirect.rule_urls() == {
            "FAQS1": "/help/#FAQ2",
            "FAQS2": "/dawson/",
            "START3": TODAYS_ORDERS,
        }

    def test_deleting_pages_keeps_the_redirect_and_reports_problems(self, home):
        dawson = make_page(home, "dawson")
        help_page = make_page(home, "help")
        redirect = make_redirect(
            dawson, rules=[("FAQS1", help_page, ""), ("START3", TODAYS_ORDERS, "")]
        )
        dawson.delete()
        help_page.delete()
        redirect = FragmentRedirect.objects.get(pk=redirect.pk)
        assert redirect.fallback_url() is None
        assert redirect.rule_urls() == {"START3": TODAYS_ORDERS}
        assert redirect.problems() == [
            "Fallback: page was deleted",
            "#FAQS1: page was deleted",
        ]

    def test_reports_unpublished_target_and_anchor_removed_later(self, home):
        dawson = make_page(home, "dawson")
        help_page = make_page(home, "help", anchors=("FAQ2",))
        redirect = make_redirect(home, rules=[("FAQS1", help_page, "FAQ2")])
        redirect.rules.create(fragment="FAQS2", target_page=dawson)
        dawson.unpublish()
        help_page.body = []
        help_page.save_revision().publish()
        assert redirect.problems() == [
            '#FAQS1: "#FAQ2" isn\'t on "Help"',
            '#FAQS2: "Dawson" isn\'t published',
        ]
        assert redirect.problems_summary().count(";") == 1

    def test_status_waits_while_a_live_page_uses_the_old_path(self, home):
        old_page = make_page(home, "old-faqs")
        redirect = make_redirect(home)
        assert redirect.status() == 'Waiting: "Old-Faqs" is still published here'
        old_page.unpublish()
        assert redirect.status() == "Active"


class TestMiddleware:
    @pytest.fixture(autouse=True)
    def build_sha(self, settings):
        """base.html shows the build SHA, which test settings leave unset."""
        settings.GITHUB_SHA = "test1234567"

    @pytest.fixture
    def redirect(self, home):
        dawson = make_page(home, "dawson")
        help_page = make_page(home, "help", anchors=("FAQ2",))
        return make_redirect(
            dawson,
            old_path="/dawson-faqs-case-management",
            rules=[("FAQS1", help_page, "FAQ2"), ("START3", TODAYS_ORDERS, "")],
        )

    def test_old_path_serves_the_interstitial(self, client, redirect):
        response = client.get("/dawson-faqs-case-management/")
        html = response.content.decode()
        assert response.status_code == 200
        assert '<meta name="robots" content="noindex">' in html
        assert '<link rel="canonical" href="http://testserver/dawson/">' in html
        # No meta refresh: it would send visitors without JavaScript to the
        # fallback before they could see the list of targets.
        assert 'http-equiv="refresh"' not in html
        data = re.search(
            r'<script id="fragment-redirect" type="application/json">(.*?)</script>',
            html,
        ).group(1)
        assert json.loads(data) == {
            "fallback": "/dawson/",
            "rules": {"FAQS1": "/help/#FAQ2", "START3": TODAYS_ORDERS},
        }

    def test_interstitial_lists_every_target_for_visitors_without_javascript(
        self, client, redirect
    ):
        html = client.get("/dawson-faqs-case-management/").content.decode()
        assert "<code>#FAQS1</code>" in html
        assert '<a href="/help/#FAQ2">Help</a>' in html
        assert "<code>#START3</code>" in html
        assert f'<a href="{TODAYS_ORDERS}">{TODAYS_ORDERS}</a>' in html
        assert '<a href="/dawson/">Dawson</a>' in html

    @pytest.mark.parametrize(
        "path", ["/dawson-faqs-case-management", "/DAWSON-FAQS-Case-Management/"]
    )
    def test_matches_without_trailing_slash_or_case(self, client, redirect, path):
        assert client.get(path).status_code == 200

    def test_live_page_at_the_old_path_wins(self, client, home, redirect):
        make_page(home, "dawson-faqs-case-management")
        response = client.get("/dawson-faqs-case-management/")
        assert response.status_code == 200
        assert b"fragment-redirect" not in response.content

    def test_other_missing_paths_still_404(self, client, redirect):
        assert client.get("/no-such-page/").status_code == 404

    def test_post_is_not_redirected(self, client, redirect):
        assert client.post("/dawson-faqs-case-management/").status_code == 404

    @pytest.mark.parametrize("is_permanent,status", [(True, 301), (False, 302)])
    def test_wagtail_redirect_at_the_old_path_wins(
        self, client, home, redirect, is_permanent, status
    ):
        """
        FragmentRedirect.clean() refuses a path a Wagtail redirect already uses,
        but nothing stops a Wagtail redirect being added at that path later (by
        hand, or automatically when a page is moved). It must still apply.
        """
        Redirect.objects.create(
            old_path="/dawson-faqs-case-management",
            redirect_link="/somewhere-else/",
            is_permanent=is_permanent,
        )
        response = client.get("/dawson-faqs-case-management/")
        assert response.status_code == status
        assert response["Location"] == "/somewhere-else/"

    def test_without_fallback_page_shows_link_home(self, client, home, redirect):
        redirect.fallback_page.delete()
        response = client.get("/dawson-faqs-case-management/")
        html = response.content.decode()
        assert response.status_code == 200
        assert 'http-equiv="refresh"' not in html
        assert "Go to the home page" in html


class TestAdminViews:
    @pytest.fixture
    def admin(self, admin_client, settings):
        settings.GITHUB_SHA = "test1234567"
        return admin_client

    def test_list_view_shows_status_and_problems(self, admin, home):
        help_page = make_page(home, "help", anchors=("FAQ2",))
        redirect = make_redirect(home, rules=[("FAQS1", help_page, "FAQ2")])
        help_page.unpublish()
        response = admin.get(reverse("wagtailsnippets_home_fragmentredirect:list"))
        html = response.content.decode()
        assert response.status_code == 200
        assert redirect.old_path in html
        assert "Active" in html
        assert "isn&#x27;t published" in html

    @staticmethod
    def add_form_data(home, fragments):
        data = {
            "old_path": "/old-faqs",
            "fallback_page": home.pk,
            "fallback_anchor": "",
            "note": "",
            "rules-TOTAL_FORMS": str(len(fragments)),
            "rules-INITIAL_FORMS": "0",
            "rules-MIN_NUM_FORMS": "0",
            "rules-MAX_NUM_FORMS": "1000",
        }
        for i, fragment in enumerate(fragments):
            data.update(
                {
                    f"rules-{i}-fragment": fragment,
                    f"rules-{i}-target_page": home.pk,
                    f"rules-{i}-target_anchor": "",
                    f"rules-{i}-external_url": "",
                    f"rules-{i}-ORDER": str(i + 1),
                }
            )
        return data

    def test_add_view_saves_redirect_with_rules(self, admin, home):
        response = admin.post(
            reverse("wagtailsnippets_home_fragmentredirect:add"),
            self.add_form_data(home, ["FAQS1", "#FAQS2"]),
        )
        assert response.status_code == 302
        redirect = FragmentRedirect.objects.get()
        assert list(redirect.rules.values_list("fragment", flat=True)) == [
            "FAQS1",
            "FAQS2",
        ]

    def test_add_view_rejects_fragments_that_match_after_normalizing(self, admin, home):
        """The formset compares raw input, so FAQS1 and #FAQS1 would both get past it."""
        response = admin.post(
            reverse("wagtailsnippets_home_fragmentredirect:add"),
            self.add_form_data(home, ["FAQS1", "#FAQS1"]),
        )
        assert response.status_code == 200
        assert "Another rule already uses this fragment." in response.content.decode()
        assert not FragmentRedirect.objects.exists()

    def test_add_view_saves_rule_with_external_url(self, admin, home):
        data = self.add_form_data(home, ["START3"])
        data.update({"rules-0-target_page": "", "rules-0-external_url": TODAYS_ORDERS})
        response = admin.post(
            reverse("wagtailsnippets_home_fragmentredirect:add"), data
        )
        assert response.status_code == 302
        rule = FragmentRedirectRule.objects.get()
        assert (rule.target_page, rule.external_url) == (None, TODAYS_ORDERS)

    def test_edit_view_rejects_new_fragment_matching_an_unchanged_rule(
        self, admin, home
    ):
        """
        An existing rule the editor didn't touch still counts: adding #FAQS1
        next to a saved FAQS1 must be a form error, not a database error.
        """
        redirect = make_redirect(home, rules=[("FAQS1", home, "")])
        existing = redirect.rules.get()
        data = self.add_form_data(home, ["FAQS1", "#FAQS1"])
        data.update({"rules-INITIAL_FORMS": "1", "rules-0-id": str(existing.pk)})
        response = admin.post(
            reverse("wagtailsnippets_home_fragmentredirect:edit", args=[redirect.pk]),
            data,
        )
        assert response.status_code == 200
        assert "Another rule already uses this fragment." in response.content.decode()
        assert list(redirect.rules.values_list("pk", "fragment")) == [
            (existing.pk, "FAQS1")
        ]

    def test_edit_view_allows_reusing_the_fragment_of_a_deleted_rule(self, admin, home):
        redirect = make_redirect(home, rules=[("FAQS1", home, "")])
        existing = redirect.rules.get()
        data = self.add_form_data(home, ["FAQS1", "#FAQS1"])
        data.update(
            {
                "rules-INITIAL_FORMS": "1",
                "rules-0-id": str(existing.pk),
                "rules-0-DELETE": "1",
            }
        )
        response = admin.post(
            reverse("wagtailsnippets_home_fragmentredirect:edit", args=[redirect.pk]),
            data,
        )
        assert response.status_code == 302
        assert list(redirect.rules.values_list("fragment", flat=True)) == ["FAQS1"]
        assert not redirect.rules.filter(pk=existing.pk).exists()
