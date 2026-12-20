"""Coney Island: lentil soup is the best thing on the menu, the Greek salad is
the next best, and hummus (with cucumber) and falafel (on a salad) join, for
the Coney Islands that have them. Admin edits are left alone."""
from django.db import migrations
from django.db.models import Max

SLUG = "coney-island"
REASONS = [
    ("Greek salad with grilled chicken",
     "The best thing on that menu is hiding in the salad section.",
     "The next best thing on the menu is hiding in the salad section."),
    ("Cup of lentil soup",
     "Lentils: tiny, brown, and on your side.",
     "Lentils: tiny, brown, and on your side. The best thing on the menu."),
]
NEW = ["Hummus with cucumber, if they have it", "Falafel on a salad, if they have it"]


def forward(apps, schema_editor):
    from romaine.starter_data import PLACES, tag_fields
    Place = apps.get_model("romaine", "Place")
    Tip = apps.get_model("romaine", "Tip")
    place = Place.objects.filter(slug=SLUG).first()
    if place is None:
        return
    for name, old, new in REASONS:
        place.tips.filter(name=name, reason=old).update(reason=new)
    known = {f.name for f in Tip._meta.get_fields()}
    starter = {t["name"]: t for _, slug, tips in PLACES if slug == SLUG for t in tips}
    for name in NEW:
        if place.tips.filter(name=name).exists():
            continue
        data = {k: v for k, v in {**starter[name], **tag_fields(SLUG, name)}.items()
                if k in known}
        Tip.objects.create(place=place, order=place.tips.aggregate(m=Max("order"))["m"] + 1,
                           **data)


class Migration(migrations.Migration):
    dependencies = [("romaine", "0020_custard_cup_is_the_treat")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
