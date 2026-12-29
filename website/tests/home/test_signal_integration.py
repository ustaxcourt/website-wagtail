import pytest
from django.utils import timezone
from wagtail.signals import workflow_approved, workflow_cancelled

from home.models.snippets.common import CommonText


@pytest.mark.django_db
@pytest.mark.parametrize("signal", [workflow_approved, workflow_cancelled])
def test_workflow_signal_clears_persisted_review_date(signal):
    snippet = CommonText.objects.create(
        name="Notice",
        text="<p>Notice text</p>",
        review_by=timezone.now(),
    )

    signal.send(sender=CommonText, instance=snippet)

    snippet.refresh_from_db()
    assert snippet.review_by is None
    assert snippet.text == "<p>Notice text</p>"
