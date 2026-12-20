"""Steakhouse wording, from Dawn's edits, and a new order: skip the bread, then
the side salad, then skip the fried appetizer. Both now score top for blood
sugar so they show up right after the bread. Admin edits are left alone."""
from django.db import migrations

SLUG = "steakhouse"
REASONS = [
    ("A steak the size of a phone book is two dinners.",
     "A steak the size of a phone book is five dinners."),
    ("A potato is innocent until it's loaded.",
     "A potato is innocent until it's filled with bacon, butter and sour cream."),
    ("It's already sweet. It doesn't need a sugar coat.",
     "It's already sweet. It doesn't need a spoonful of anything."),
]
FIRST = ["Skip the bread and butter", "Side salad, dressing on the side",
         "Skip the fried appetizer"]


def forward(apps, schema_editor):
    Tip = apps.get_model("romaine", "Tip")
    tips = Tip.objects.filter(place__slug=SLUG)
    for old, new in REASONS:
        tips.filter(reason=old).update(reason=new)
    tips.filter(name="Side salad, dressing on the side", helps_sugar=2).update(helps_sugar=3)
    tips.filter(name="Skip the fried appetizer", helps_sugar=2).update(helps_sugar=3)
    tips.filter(name="Skip the bread and butter", helps_weight=2).update(helps_weight=3)
    # Put the three first, then everything else in its current order.
    rest = [t for t in tips.order_by("order", "pk") if t.name not in FIRST]
    ordered = [t for name in FIRST for t in tips.filter(name=name, is_star=False)] + rest
    for i, tip in enumerate(ordered):
        if tip.order != i:
            tip.order = i
            tip.save(update_fields=["order"])


class Migration(migrations.Migration):
    dependencies = [("romaine", "0022_diner_wording_pie_treat")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
