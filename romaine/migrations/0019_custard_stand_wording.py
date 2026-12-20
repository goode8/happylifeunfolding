"""Burger & custard stand wording, from Dawn's edits. Only rows still holding
the old text change, so anything edited in admin is left alone."""
from django.db import migrations

SLUG = "burger-custard-stand"
CHANGES = [("The butter-toasted bun is the burger's sidekick, not its soulmate.", "It's not a soulmate."), ("Beans in a patty. The grill doesn't mind.", 'Beans in a patty. Go for it!'), ('Two patties is a commitment. One is a date.', 'Skip the two-pher.'), ('Crispy is a nice word for fried.', 'Crispy is another word for fried.')]


def forward(apps, schema_editor):
    Tip = apps.get_model("romaine", "Tip")
    for old, new in CHANGES:
        Tip.objects.filter(place__slug=SLUG, reason=old).update(reason=new)


class Migration(migrations.Migration):
    dependencies = [("romaine", "0018_tip_calories")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
