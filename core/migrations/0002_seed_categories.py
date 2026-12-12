from django.db import migrations
from django.utils.text import slugify


def create_categories(apps, schema_editor):
    Category = apps.get_model("core", "Category")
    names = ["Programming", "Design", "Languages", "Marketing", "Music", "Photography", "Business", "Mathematics", "Other"]
    for name in names:
        Category.objects.get_or_create(name=name, defaults={"slug": slugify(name)})


def remove_categories(apps, schema_editor):
    Category = apps.get_model("core", "Category")
    Category.objects.filter(name__in=["Programming", "Design", "Languages", "Marketing", "Music", "Photography", "Business", "Mathematics", "Other"]).delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0001_initial")]
    operations = [migrations.RunPython(create_categories, remove_categories)]
