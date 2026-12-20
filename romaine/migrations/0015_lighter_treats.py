"""Lighter special-occasion treats (none over 2½ carb servings), no cheesecake,
and a plainer reason on the Italian cream-sauce tip."""
from django.db import migrations
from django.db.models import Max

# place slug -> {old treat name: new treat name}
RENAMES = {
    "burger-place": {"The fries": "A small fries", "A small shake": "A kid-size shake"},
    "burger-custard-stand": {"A custard cone": "A single-scoop cone", "The fries": "A small fries"},
    "coney-island": {"Chili cheese fries": "A small fries"},
    "american-diner": {"A whole slice of pie": "A slice of pie, two forks"},
    "steakhouse": {"The warm rolls": "One warm roll",
                   "A slice of cheesecake": "Berries and a little whipped cream"},
    "breakfast-house": {"The pancake stack": "One pancake"},
    "italian": {"The bread basket": "A piece of the bread", "Tiramisu": "Tiramisu, two spoons"},
    "pizza-place": {"Garlic knots": "One garlic knot"},
    "mexican": {"Chips and salsa": "A few chips with salsa"},
    "taco-truck": {"A churro": "A churro"},
    "coffee-shop": {"A pastry": "A pastry, shared"},
    "buffet": {"One real dessert": "The best dessert on the bar"},
    "potluck": {"A real slice of cake": "A small slice of cake"},
    "home": {"Dessert night": "Dessert night"},
}
OLD_CREAM = "Cream sauce is soup that gave up."
NEW_CREAM = "Cream sauce is rich and high in calories. Consider red sauce every time."


def forward(apps, schema_editor):
    from romaine.starter_data import STARS
    Place = apps.get_model("romaine", "Place")
    Tip = apps.get_model("romaine", "Tip")
    known = {f.name for f in Tip._meta.get_fields()}
    for slug, renames in RENAMES.items():
        place = Place.objects.filter(slug=slug).first()
        if place is None:
            continue
        new = {d["name"]: {k: v for k, v in d.items() if k in known} for d in STARS[slug]}
        for old_name, new_name in renames.items():
            data = new.get(new_name)
            if data is None:  # renamed again by a later migration
                continue
            row = place.tips.filter(name=old_name, is_star=True).first()
            if place.tips.filter(name=new_name, is_star=True).exclude(
                    pk=getattr(row, "pk", None)).exists():
                if row:
                    row.delete()
                continue
            if row:
                for k, v in data.items():
                    setattr(row, k, v)
                row.save()
            else:
                order = (place.tips.aggregate(m=Max("order"))["m"] or 0) + 1
                Tip.objects.create(place=place, order=order, **data)
    Tip.objects.filter(is_star=True, name__icontains="cheesecake").delete()
    Tip.objects.filter(reason=OLD_CREAM).update(reason=NEW_CREAM)


class Migration(migrations.Migration):
    dependencies = [("romaine", "0014_special_occasion_treat_label")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
