import runpy

import pytest
from django.test import RequestFactory, override_settings
from django.urls import Resolver404

# runpy re-executes app.urls, which is already imported; that is intended here.
pytestmark = pytest.mark.filterwarnings(
    "ignore:'app.urls' found in sys.modules:RuntimeWarning"
)


def load_patterns(*, debug, environment):
    with override_settings(DEBUG=debug, ENVIRONMENT=environment):
        return runpy.run_module("app.urls")["urlpatterns"]


def resolve_first(patterns, path):
    for pattern in patterns:
        try:
            match = pattern.resolve(path)
        except Resolver404:
            continue
        if match:
            return match
    return None


@pytest.mark.parametrize("debug", [False, True])
def test_local_environment_prioritizes_local_admin_login(debug):
    patterns = load_patterns(debug=debug, environment="local")

    match = resolve_first(patterns, "admin/login/")
    response = match.func(RequestFactory().get("/admin/login/"))

    assert response.status_code == 302
    assert response.url == "/admin/local-login/"


def test_nonlocal_environment_uses_wagtail_admin_login():
    patterns = load_patterns(debug=False, environment="production")

    match = resolve_first(patterns, "admin/login/")

    assert match.url_name == "wagtailadmin_login"
    assert match.func.view_class.__module__.startswith("wagtail.")


def test_debug_mode_exposes_development_login_and_media_routes():
    patterns = load_patterns(debug=True, environment="production")

    match = resolve_first(patterns, "local-login/")
    response = match.func(RequestFactory().get("/local-login/"))
    assert response.status_code == 302
    assert response.url == "/admin/local-login/"
    assert (
        resolve_first(patterns, "media/example.pdf").func.__module__
        == "django.views.static"
    )


def test_non_debug_mode_does_not_add_development_login_or_media_routes():
    patterns = load_patterns(debug=False, environment="production")
    routes = [str(pattern.pattern) for pattern in patterns]

    assert "local-login/" not in routes
    assert not any(route.startswith("^media/") for route in routes)
