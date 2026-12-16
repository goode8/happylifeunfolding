"""Add the Steakhouse, right after the American diner, with its tips and star foods.
Skipped if a place with that slug already exists."""
from django.db import migrations
from django.db.models import F

SLUG = "steakhouse"


def forward(apps, schema_editor):
    from romaine.starter_data import PLACES, STARS, tag_fields
    Place = apps.get_model("romaine", "Place")
    Tip = apps.get_model("romaine", "Tip")
    if Place.objects.filter(slug=SLUG).exists():
        return
    diner = Place.objects.filter(slug="american-diner").first()
    order = diner.order + 1 if diner else Place.objects.count()
    Place.objects.filter(order__gte=order).update(order=F("order") + 1)
    name, _, tips = next(p for p in PLACES if p[1] == SLUG)
    place = Place.objects.create(name=name, slug=SLUG, order=order)
    known = {f.name for f in Tip._meta.get_fields()}
    for i, data in enumerate(tips + STARS.get(SLUG, [])):
        data = {**data, **tag_fields(SLUG, data["name"])} if not data.get("is_star") else data
        Tip.objects.create(place=place, order=i,
                           **{k: v for k, v in data.items() if k in known})


def backward(apps, schema_editor):
    apps.get_model("romaine", "Place").objects.filter(slug=SLUG).delete()


class Migration(migrations.Migration):
    dependencies = [("romaine", "0012_tip_is_star")]
    operations = [migrations.RunPython(forward, backward)]
