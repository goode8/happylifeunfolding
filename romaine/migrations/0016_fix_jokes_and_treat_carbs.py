"""Replace a few jokes (the "dare" ones, a repeat or two, the bad-marriage line)
and round treat carb counts up so they never undercount. Rows already edited
in admin are left alone: each change only applies if the old value is still there."""
from decimal import Decimal

from django.db import migrations

REASONS = [
    ("coney-island", "The bun was just holding things together. Like a bad marriage.",
     "The bun was just holding things together. The bowl can do that."),
    ("coney-island", "They're a dare, not a side.",
     "Fries under chili under cheese. That's three meals in one basket."),
    ("steakhouse", "A steak the size of a phone book is a dare, not dinner.",
     "A steak the size of a phone book is two dinners."),
    ("breakfast-house", "One pancake is breakfast. Four is a dare.",
     "One pancake is breakfast. Four is a sugar spike."),
    ("buffet", "The big plate is a dare.",
     "A smaller plate looks full with less food."),
    ("coney-island", "A big pop is dessert pretending to be a drink.",
     "A big pop has more sugar than a slice of cake."),
    ("fried-chicken", "Breading is bread in a trench coat.",
     "Most of the grease lives in the breading."),
]
CARBS = [
    ("burger-place", "A kid-size shake", "2.5", "4"),
    ("burger-custard-stand", "A single-scoop cone", "2.5", "3"),  # cup since 0020
    ("breakfast-house", "One pancake", "2.5", "3"),
    ("italian", "Tiramisu, two spoons", "1.5", "2"),
    ("pizza-place", "One garlic knot", "1.5", "2"),
    ("sandwich-shop", "A cookie", "2", "3"),
    ("potluck", "A small slice of cake", "2", "3"),
    ("buffet", "The best dessert on the bar", "2", "3"),
]


def forward(apps, schema_editor):
    Tip = apps.get_model("romaine", "Tip")
    for slug, old, new in REASONS:
        Tip.objects.filter(place__slug=slug, reason=old).update(reason=new)
    for slug, name, old, new in CARBS:
        Tip.objects.filter(place__slug=slug, name=name, is_star=True,
                           carb_servings=Decimal(old)).update(carb_servings=Decimal(new))


class Migration(migrations.Migration):
    dependencies = [("romaine", "0015_lighter_treats")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
