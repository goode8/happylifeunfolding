"""Sandwich shop: sliced turkey is processed meat too, so the turkey tip becomes
tuna, and a veggie patty joins. Tips already edited in admin are left alone."""
from django.db import migrations
from django.db.models import Max

SLUG = "sandwich-shop"


def forward(apps, schema_editor):
    from romaine.starter_data import PLACES, tag_fields
    Place = apps.get_model("romaine", "Place")
    Tip = apps.get_model("romaine", "Tip")
    place = Place.objects.filter(slug=SLUG).first()
    if place is None:
        return
    starter = {t["name"]: t for _, slug, tips in PLACES if slug == SLUG for t in tips}

    def data(name):
        known = {f.name for f in Tip._meta.get_fields()}
        return {k: v for k, v in {**starter[name], **tag_fields(SLUG, name)}.items()
                if k in known}

    turkey = place.tips.filter(name="Turkey or chicken over salami",
                               say_this="Turkey instead of the cured meats, please.")
    if not place.tips.filter(name="Tuna instead of deli meat").exists():
        if turkey.exists():
            turkey.update(**data("Tuna instead of deli meat"))
        else:
            Tip.objects.create(place=place, order=place.tips.aggregate(m=Max("order"))["m"] + 1,
                               **data("Tuna instead of deli meat"))
    if not place.tips.filter(name="Veggie patty").exists():
        hummus = place.tips.filter(name="Hummus and veggie sandwich").first()
        order = hummus.order if hummus else place.tips.aggregate(m=Max("order"))["m"] + 1
        Tip.objects.create(place=place, order=order, **data("Veggie patty"))

    place.tips.filter(name="Whole-grain bread",
                      reason="More fiber, slower sugar. The turkey won't mind.").update(
        reason=starter["Whole-grain bread"]["reason"])


class Migration(migrations.Migration):
    dependencies = [("romaine", "0009_processed_meat_alcohol_cholesterol")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
