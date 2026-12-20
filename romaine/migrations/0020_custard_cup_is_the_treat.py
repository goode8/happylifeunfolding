"""Kid-size custard is a treat, not an everyday tip. The regular tip goes away and
the kid-size cup replaces the single-scoop cone as the stand's special-occasion treat."""
from django.db import migrations

SLUG = "burger-custard-stand"
NAME = "Kid-size custard in a cup"


def forward(apps, schema_editor):
    from romaine.starter_data import STARS
    Tip = apps.get_model("romaine", "Tip")
    known = {f.name for f in Tip._meta.get_fields()}
    data = {k: v for d in STARS[SLUG] if d["name"] == NAME for k, v in d.items() if k in known}
    Tip.objects.filter(place__slug=SLUG, name=NAME, is_star=False).delete()
    Tip.objects.filter(place__slug=SLUG, name="Skip the custard today",
                       conflict_group="custard").update(conflict_group="")
    cone = Tip.objects.filter(place__slug=SLUG, name="A single-scoop cone", is_star=True)
    if not Tip.objects.filter(place__slug=SLUG, name=NAME, is_star=True).exists():
        cone.update(**data)
    else:
        cone.delete()


class Migration(migrations.Migration):
    dependencies = [("romaine", "0019_custard_stand_wording")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
