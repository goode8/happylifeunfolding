"""Dawn's big wording pass (pancake house through home). Each changed tip is
re-synced from starter_data under its new name; removed tips are deleted and
new ones added. Treats at the taco truck, potluck and home are replaced."""
from django.db import migrations
from django.db.models import F, Max

# (place slug, old name, new name): rows re-synced from the starter data.
SYNC = [
    ("breakfast-house", "One pancake, not a stack", "One pancake, not a stack"),
    ("breakfast-house", "Syrup on the side", "Leave the syrup on the table"),
    ("italian", "Send the bread basket back", "Send the bread basket back"),
    ("mexican", "Side salad instead of rice", "Side salad instead of rice"),
    ("mexican", "Easy on cheese and sour cream", "Easy on cheese and skip the sour cream"),
    ("taco-truck", "Corn tortillas", "Corn tortillas, not flour"),
    ("taco-truck", "Water, not the fruit drink", "Water, not the fruit drink"),
    ("chinese", "Brown rice instead of white", "Brown rice instead of white"),
    ("middle-eastern", "Veggies with the hummus instead of pita",
     "Veggies with hummus instead of pita"),
    ("middle-eastern", "Half the pita", "Skip the pita"),
    ("sandwich-shop", "Whole-grain bread", "Whole-grain bread"),
    ("coffee-shop", "No syrup", "No syrup"),
    ("coffee-shop", "Half the syrup", "If you have to have it, half the syrup"),
    ("buffet", "One small dessert", "If you must, only one small dessert"),
    ("potluck", "Bring a dish you can eat", "Bring a dish you can eat, and plenty of it"),
    ("potluck", "A sliver of cake", "A sliver of cake"),
    ("potluck", "Pass on dessert, kindly", "Pass on dessert, kindly"),
]
DELETE = [("mexican", "Half the rice")]
# (place slug, new tip name, put it before this tip)
NEW = [
    ("coffee-shop", "Half a whole-wheat bagel", "Egg bites or egg sandwich"),
    ("potluck", "Eat a little before you go", "Start at the veggie tray"),
    ("potluck", "Skip the hot dogs and brats", "Start at the veggie tray"),
    ("home", "Keep ice cream out of the house", "Fill half the plate with vegetables first"),
    ("home", "Cook with herbs and spices", "Fill half the plate with vegetables first"),
    ("home", "Try pickled and fermented foods", "Fill half the plate with vegetables first"),
]
STARS = [  # (place slug, old treat name, new treat name)
    ("taco-truck", "A churro", "A churro, shared"),
    ("potluck", "A small slice of cake", "A small dessert"),
    ("home", "Dessert night", "A small piece of dark chocolate"),
]


def forward(apps, schema_editor):
    from romaine import starter_data as sd
    Place = apps.get_model("romaine", "Place")
    Tip = apps.get_model("romaine", "Tip")
    known = {f.name for f in Tip._meta.get_fields()}
    tips_by_place = {slug: {t["name"]: t for t in tips} for _, slug, tips in sd.PLACES}
    stars_by_place = {slug: {t["name"]: t for t in ts} for slug, ts in sd.STARS.items()}

    def data(slug, name, star=False):
        if star:
            d = stars_by_place[slug][name]
        else:
            d = {**tips_by_place[slug][name], **sd.tag_fields(slug, name)}
        return {k: v for k, v in d.items() if k in known}

    def sync(slug, old, new, star=False):
        rows = Tip.objects.filter(place__slug=slug, is_star=star)
        if rows.filter(name=new).exists() and old != new:
            rows.filter(name=old).delete()
            row = rows.get(name=new)
        else:
            row = rows.filter(name=old).first()
        if row is None:
            return
        for k, v in data(slug, new, star).items():
            setattr(row, k, v)
        row.save()

    for slug, old, new in SYNC:
        sync(slug, old, new)
    for slug, old, new in STARS:
        sync(slug, old, new, star=True)
    for slug, name in DELETE:
        Tip.objects.filter(place__slug=slug, name=name, is_star=False).delete()

    for slug, name, before in NEW:
        place = Place.objects.filter(slug=slug).first()
        if place is None or place.tips.filter(name=name).exists():
            continue
        anchor = place.tips.filter(name=before).first()
        order = anchor.order if anchor else place.tips.aggregate(m=Max("order"))["m"] + 1
        place.tips.filter(order__gte=order).update(order=F("order") + 1)
        Tip.objects.create(place=place, order=order, **data(slug, name))

    # Coffee shop: "No syrup" first, then the half-syrup fallback.
    coffee = Tip.objects.filter(place__slug="coffee-shop", is_star=False)
    no, half = (coffee.filter(name="No syrup").first(),
                coffee.filter(name="If you have to have it, half the syrup").first())
    if no and half and no.order > half.order:
        no.order, half.order = half.order, no.order
        no.save(update_fields=["order"])
        half.save(update_fields=["order"])


class Migration(migrations.Migration):
    dependencies = [("romaine", "0023_steakhouse_wording_order")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
