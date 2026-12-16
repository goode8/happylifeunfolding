"""Add the processed-meat and alcohol tips, the cholesterol line on plant proteins,
and the "coney" conflict group. Matches by place slug and tip name; anything
already edited in admin is left alone."""
from django.db import migrations
from django.db.models import Max

NEW_TIPS = {
    "burger-place": ["Skip the alcohol", "Just one drink, with food"],
    "coney-island": ["Skip the hot dog today"],
    "american-diner": ["Hold the bacon and sausage"],
    "breakfast-house": ["Hold the bacon and sausage"],
    "italian": ["Skip the alcohol", "Just one drink, with food"],
    "pizza-place": ["No pepperoni or sausage"],
    "mexican": ["Skip the alcohol", "Just one drink, with food"],
    "sandwich-shop": ["Skip the deli meat"],
    "potluck": ["Skip the alcohol", "Just one drink, with food"],
    "home": ["Go easy on bacon, ham and lunch meat", "Skip the alcohol",
             "Just one drink, with food"],
}

# (slug, name, old reason) -> new reason comes from starter_data.
CHOLESTEROL = [
    ("burger-place", "Veggie or bean burger", "Beans don't hold grudges."),
    ("breakfast-house", "Tofu scramble", "Tofu: the egg that never met a chicken."),
    ("home", "Beans or lentils as the protein",
     "A can of beans is dinner that waited patiently."),
]


def forward(apps, schema_editor):
    from romaine.starter_data import PLACES, tag_fields
    Place = apps.get_model("romaine", "Place")
    Tip = apps.get_model("romaine", "Tip")
    starter = {(slug, t["name"]): t for _, slug, tips in PLACES for t in tips}

    for slug, names in NEW_TIPS.items():
        place = Place.objects.filter(slug=slug).first()
        if place is None:
            continue
        order = (place.tips.aggregate(m=Max("order"))["m"] or 0) + 1
        for name in names:
            if place.tips.filter(name=name).exists():
                continue
            known = {f.name for f in Tip._meta.get_fields()}
            data = {k: v for k, v in {**starter[(slug, name)], **tag_fields(slug, name)}.items()
                    if k in known}
            Tip.objects.create(place=place, order=order, **data)
            order += 1

    for slug, name, old in CHOLESTEROL:
        Tip.objects.filter(place__slug=slug, name=name, reason=old).update(
            reason=starter[(slug, name)]["reason"])

    Tip.objects.filter(place__slug="coney-island", conflict_group="",
                       name__in=["One coney, not two", "Coney in a bowl, no bun"]
                       ).update(conflict_group="coney")


class Migration(migrations.Migration):
    dependencies = [("romaine", "0008_tip_is_reminder")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
