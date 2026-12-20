"""Diner wording, from Dawn's edits, and "Split the pie" becomes the diner's
special-occasion treat (replacing "A slice of pie, two forks"). Admin edits are
left alone."""
from django.db import migrations

SLUG = "american-diner"


def forward(apps, schema_editor):
    from romaine.starter_data import STARS
    Tip = apps.get_model("romaine", "Tip")
    tips = Tip.objects.filter(place__slug=SLUG)
    tips.filter(name="Skip the toast", reason="Toast is just a plate for butter.").update(
        name="Skip the white toast", reason="Toast is just a vehicle for butter.")
    tips.filter(name="Split the pie", is_star=False).delete()
    # Hash browns are fried and calorie dense: the swap is the diner's best weight tip now.
    tips.filter(name="Sliced tomatoes instead of hash browns", helps_weight=2).update(helps_weight=3)
    known = {f.name for f in Tip._meta.get_fields()}
    data = {k: v for d in STARS[SLUG] if d["name"] == "Split the pie"
            for k, v in d.items() if k in known}
    old = tips.filter(name="A slice of pie, two forks", is_star=True)
    if tips.filter(name="Split the pie", is_star=True).exists():
        old.delete()
    else:
        old.update(**data)


class Migration(migrations.Migration):
    dependencies = [("romaine", "0021_coney_hummus_falafel")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
