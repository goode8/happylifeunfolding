"""Indian: Dawn's pick for the vegetable-dish line ("Rice just takes up room").
Admin edits are left alone: only the old wording is replaced."""
from django.db import migrations

OLD = "Eggplant and okra soak up the spices. Rice just soaks up the plate."
NEW = "Eggplant and okra soak up the spices. Rice just takes up room."


def forward(apps, schema_editor):
    Tip = apps.get_model("romaine", "Tip")
    Tip.objects.filter(place__slug="indian", name="Vegetable dish instead of rice",
                       reason=OLD).update(reason=NEW)


class Migration(migrations.Migration):
    dependencies = [("romaine", "0025_indian")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
