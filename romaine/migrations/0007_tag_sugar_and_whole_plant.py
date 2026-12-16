"""Tag starter tips as whole-food plant-based or having sugar/sweetener.
Matches by place slug and tip name, so renamed tips are left alone."""
from django.db import migrations


def tag(apps, schema_editor):
    from romaine.starter_data import SUGARY, WHOLE_PLANT
    Tip = apps.get_model("romaine", "Tip")
    for slug, names in WHOLE_PLANT.items():
        Tip.objects.filter(place__slug=slug, name__in=names).update(is_whole_plant=True)
    for slug, names in SUGARY.items():
        Tip.objects.filter(place__slug=slug, name__in=names).update(has_sugar=True)


class Migration(migrations.Migration):
    dependencies = [("romaine", "0006_sugar_and_whole_plant_tags")]
    operations = [migrations.RunPython(tag, migrations.RunPython.noop)]
