"""Burger place wording, from Dawn's edits. Only rows still holding the old
text change, so anything edited in admin is left alone."""
from django.db import migrations

SLUG = "burger-place"
CHANGES = [  # (tip name, field, old, new)
    ("Baked potato instead of fries", "reason",
     "Same potato. Fewer bad decisions in the fryer.", "Good alternative."),
    ("Veggie or bean burger", "reason",
     "Beans don't hold grudges. Or cholesterol. Cholesterol only comes from animal foods.",
     "Good alternative."),
    ("Grilled chicken, not fried", "reason",
     "Breading is just bread in a trench coat.",
     "Breading is just more fat and calories. Skip it."),
    ("Water instead of soda", "reason",
     "A big soda is dessert pretending to be a drink.",
     "Both are dessert pretending to be a drink. Make a new habit. Ask for lemon if you like."),
    ("Water instead of soda", "name",
     "Water instead of soda", "Water instead of soda or diet soda"),
    ("Skip the alcohol", "reason",
     "Alcohol is empty calories that also unbuttons your willpower.",
     "Alcohol is empty calories that also interrupts your willpower."),
]


def forward(apps, schema_editor):
    Tip = apps.get_model("romaine", "Tip")
    for name, field, old, new in CHANGES:
        Tip.objects.filter(place__slug=SLUG, **{"name": name, field: old}).update(**{field: new})


class Migration(migrations.Migration):
    dependencies = [("romaine", "0016_fix_jokes_and_treat_carbs")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
