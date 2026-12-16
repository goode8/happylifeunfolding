"""Load the starter places and tips. Skips any place that already exists,
so edits made in admin are never overwritten."""
from django.db import migrations


def load(apps, schema_editor):
    from romaine.starter_data import PLACES
    Place = apps.get_model("romaine", "Place")
    Tip = apps.get_model("romaine", "Tip")
    for place_order, (name, slug, tips) in enumerate(PLACES):
        if Place.objects.filter(slug=slug).exists():
            continue
        place = Place.objects.create(name=name, slug=slug, order=place_order)
        known = {f.name for f in Tip._meta.get_fields()}
        Tip.objects.bulk_create(
            Tip(place=place, order=i, **{k: v for k, v in tip.items() if k in known})
            for i, tip in enumerate(tips))


def unload(apps, schema_editor):
    from romaine.starter_data import PLACES
    apps.get_model("romaine", "Place").objects.filter(
        slug__in=[slug for _, slug, _ in PLACES]).delete()


class Migration(migrations.Migration):
    dependencies = [("romaine", "0001_initial")]
    operations = [migrations.RunPython(load, unload)]
