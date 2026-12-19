from django.db import migrations
from django.db.models import Q


def delete_reference_index_rows(apps, schema_editor):
    """
    Delete Wagtail's reference index rows for fragment redirects.

    Nothing else removes them once the model is gone, and Wagtail can't load the
    source object of a leftover row, which breaks the usage and delete views of
    every page a redirect pointed to.
    """
    ReferenceIndex = apps.get_model("wagtailcore", "ReferenceIndex")
    models = ["fragmentredirect", "fragmentredirectrule"]
    ReferenceIndex.objects.using(schema_editor.connection.alias).filter(
        Q(content_type__app_label="home", content_type__model__in=models)
        | Q(base_content_type__app_label="home", base_content_type__model__in=models)
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("home", "0176_fragmentredirect"),
    ]

    operations = [
        migrations.RunPython(delete_reference_index_rows, migrations.RunPython.noop),
        migrations.DeleteModel(name="FragmentRedirectRule"),
        migrations.DeleteModel(name="FragmentRedirect"),
    ]
