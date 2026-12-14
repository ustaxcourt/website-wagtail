import json
import logging

from django.db import migrations

logger = logging.getLogger(__name__)

OLD_HREF = 'href=\\"/efile-a-petition\\"'
NEW_HREF = 'href=\\"/dawson-how-to-e-file-a-petition\\"'


def _replace_href(raw):
    serialized = raw if isinstance(raw, str) else json.dumps(raw)
    if OLD_HREF not in serialized:
        return None
    return serialized.replace(OLD_HREF, NEW_HREF)


def update_efile_instructions_link(apps, schema_editor):
    PetitionerExperiencePage = apps.get_model("home", "PetitionerExperiencePage")
    Revision = apps.get_model("wagtailcore", "Revision")

    pages = 0
    revisions = 0
    for page in PetitionerExperiencePage.objects.filter(
        slug="petitioners-prepare-to-file"
    ).iterator():
        data = _replace_href(list(page.body.raw_data))
        if data is not None:
            page.body = data
            page.save(update_fields=["body"])
            pages += 1

        for revision in Revision.objects.filter(
            object_id=str(page.page_ptr_id),
            base_content_type__app_label="wagtailcore",
            base_content_type__model="page",
        ).iterator():
            content = revision.content
            if not isinstance(content, dict) or "body" not in content:
                continue
            data = _replace_href(content["body"])
            if data is not None:
                content["body"] = data
                revision.content = content
                revision.save(update_fields=["content"])
                revisions += 1

    logger.info(
        "0175: modified %s page(s) and %s revision(s) to update the electronic filing instructions link.",
        pages,
        revisions,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("home", "0174_alter_enhancedstandardpage_show_floating_definitions_button"),
        ("wagtailcore", "0097_baselogentry_uuid_action_timestamp_indexes"),
    ]

    operations = [
        migrations.RunPython(
            update_efile_instructions_link,
            migrations.RunPython.noop,
        ),
    ]
