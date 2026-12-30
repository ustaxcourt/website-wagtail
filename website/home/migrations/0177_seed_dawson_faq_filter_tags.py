from django.db import migrations
from django.utils import timezone

# FilterTags for the DAWSON FAQs page (WEB-14).
TAGS = [
    ("getting-started", "Getting Started"),
    ("account-management", "Account Management"),
    ("admissions-practitioner-accounts", "Admissions & Practitioner Accounts"),
    ("filing-fees", "Filing & Fees"),
    ("case-types-document-handling", "Case Types & Document Handling"),
    ("electronic-filing", "Electronic Filing"),
    ("public-access-searching", "Public Access & Searching"),
    ("troubleshooting-support", "Troubleshooting & Support"),
]


def seed_filter_tags(apps, schema_editor):
    FAQFilterTag = apps.get_model("home", "FAQFilterTag")
    now = timezone.now()
    for slug, name in TAGS:
        if FAQFilterTag.objects.filter(name__iexact=name).exists():
            continue
        FAQFilterTag.objects.get_or_create(
            slug=slug,
            defaults={
                "name": name,
                "live": True,
                "first_published_at": now,
                "last_published_at": now,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("home", "0176_fragmentredirect")]

    operations = [migrations.RunPython(seed_filter_tags, migrations.RunPython.noop)]
