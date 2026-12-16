"""Tag the starter tips with what their food contains (meat / eggs & dairy /
processed). Matches by place slug and tip name, so renamed tips are left alone."""
from django.db import migrations


def tag(apps, schema_editor):
    from romaine.starter_data import TAGS, tag_fields
    Tip = apps.get_model("romaine", "Tip")
    known = {f.name for f in Tip._meta.get_fields()}
    for slug, names in TAGS.items():
        for name in names:
            fields = {k: v for k, v in tag_fields(slug, name).items() if k in known}
            Tip.objects.filter(place__slug=slug, name=name).update(**fields)


class Migration(migrations.Migration):
    dependencies = [("romaine", "0003_tip_food_tags")]
    operations = [migrations.RunPython(tag, migrations.RunPython.noop)]
