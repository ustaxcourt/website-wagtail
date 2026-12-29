from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from django.test import RequestFactory

from home.models.pages.home_page import HomePage
from home.models.pages.internship import InternshipPrograms
from home.models.pages.judges_recruiting import JudgesRecruiting
from home.models.snippets.news_item import NewsItem


pytestmark = pytest.mark.django_db


def test_homepage_context_filters_actual_cards_and_news():
    now = datetime(2026, 12, 8, 12, tzinfo=timezone.utc)
    day = timedelta(days=1)
    page = HomePage(
        title="Home",
        slug="home",
        static_text_cards=[
            ("card", {"title": "At boundary", "start_date": now, "end_date": now}),
            ("card", {"title": "Future", "start_date": now + day}),
            ("card", {"title": "Expired", "end_date": now - day}),
            ("card", {"title": "Always"}),
        ],
    )
    for title, publish_date, expiration, live in [
        ("Older", now - 2 * day, None, True),
        ("Newer", now - day, now, True),
        ("Expired", now - day, now - day, True),
        ("Future", now + day, None, True),
        ("Draft", now - day, None, False),
    ]:
        NewsItem.objects.create(
            title=title,
            image=None,
            publish_date=publish_date,
            homepage_display_expiration_date=expiration,
            live=live,
        )

    with patch("django.utils.timezone.now", return_value=now):
        context = page.get_context(RequestFactory().get("/"))

    assert [card["title"] for card in context["live_static_text_cards"]] == [
        "At boundary",
        "Always",
    ]
    assert list(context["news_items"].values_list("title", flat=True)) == [
        "Newer",
        "Older",
    ]
    assert context["press_release_page_url"] == "/news-and-announcements/"


def test_internships_keep_content_and_only_include_open_date_ranges():
    today = date(2026, 12, 8)
    day = timedelta(days=1)
    page = InternshipPrograms(
        title="Internships",
        slug="internships",
        internship_programs=[
            ("h2", "Current opportunities"),
            (
                "internship",
                {
                    "description": "<p>Open today</p>",
                    "display_from": today,
                    "closing_date": today,
                },
            ),
            (
                "internship",
                {
                    "description": "<p>Future</p>",
                    "display_from": today + day,
                    "closing_date": today + 2 * day,
                },
            ),
            ("paragraph", "<p>Apply online</p>"),
            (
                "internship",
                {
                    "description": "<p>Expired</p>",
                    "display_from": today - 2 * day,
                    "closing_date": today - day,
                },
            ),
        ],
    )

    with patch("home.models.pages.internship.date", wraps=date) as mock_date:
        mock_date.today.return_value = today
        context = page.get_context(RequestFactory().get("/internships/"))

    blocks = context["active_internships"]
    assert [block.block_type for block in blocks] == ["h2", "internship", "paragraph"]
    assert "Open today" in str(blocks[1].value["description"])
    assert "no_opportunities_message" not in context


def test_recruiting_context_filters_dates_and_preserves_message():
    today = date(2026, 12, 8)
    day = timedelta(days=1)
    page = JudgesRecruiting(
        title="Recruiting",
        slug="recruiting",
        judges_recruiting=[
            ("message", "<p>Check back later</p>"),
            (
                "judge",
                [
                    {
                        "description": "<p>Open today</p>",
                        "display_from": today,
                        "display_to": today,
                    },
                    {"description": "<p>Open ended</p>"},
                    {"description": "<p>Future</p>", "display_from": today + day},
                    {"description": "<p>Expired</p>", "display_to": today - day},
                ],
            ),
        ],
    )

    with patch("home.models.pages.judges_recruiting.date", wraps=date) as mock_date:
        mock_date.today.return_value = today
        context = page.get_context(RequestFactory().get("/recruiting/"))

    assert "Check back later" in str(context["message"])
    assert [str(judge["description"]) for judge in context["judges_recruiting"]] == [
        "<p>Open today</p>",
        "<p>Open ended</p>",
    ]
