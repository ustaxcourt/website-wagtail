from django.test import RequestFactory
import pytest
from home.models.pages.low_income_taxpayer_clinic import LITCPage


pytestmark = pytest.mark.django_db


def test_litc_context_sorts_states_cities_and_clinics():
    page = LITCPage(
        title="Clinics",
        slug="clinics",
        low_income_taxpayer_clinics=[
            ("state", {"state": "Wyoming", "cities": []}),
            (
                "state",
                {
                    "state": "alabama",
                    "cities": [
                        {"name": "zebra", "clinics": [{"name": "Second"}]},
                        {
                            "name": "Apple",
                            "clinics": [{"name": "zulu"}, {"name": "Alpha"}],
                        },
                    ],
                },
            ),
        ],
        remote_clinics=[
            (
                "remote",
                {
                    "position": "top",
                    "text": "Available nationwide",
                    "clinics": [{"name": "Zulu"}, {"name": "alpha"}],
                },
            )
        ],
    )
    context = page.get_context(RequestFactory().get("/clinics/"))

    assert [state["state"] for state in context["sorted_clinics"]] == [
        "alabama",
        "Wyoming",
    ]
    cities = context["sorted_clinics"][0]["cities"]
    assert [city["name"] for city in cities] == ["Apple", "zebra"]
    assert [clinic["name"] for clinic in cities[0]["clinics"]] == ["Alpha", "zulu"]
    assert context["remote"]["position"] == "top"
    assert context["remote"]["text"] == "Available nationwide"
    assert [clinic["name"] for clinic in context["remote"]["clinics"]] == [
        "alpha",
        "Zulu",
    ]


@pytest.mark.parametrize("remote_clinics", [[], [("remote", {"clinics": []})]])
def test_litc_context_hides_remote_section_without_clinics(remote_clinics):
    page = LITCPage(title="Clinics", slug="clinics", remote_clinics=remote_clinics)

    context = page.get_context(RequestFactory().get("/clinics/"))

    assert context["sorted_clinics"] == []
    assert context["remote"] is None
