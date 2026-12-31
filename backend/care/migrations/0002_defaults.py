from django.db import migrations


def defaults(apps, schema_editor):
    apps.get_model("care", "SchedulingPolicy").objects.using(schema_editor.connection.alias).create()


class Migration(migrations.Migration):
    dependencies = [("care", "0001_initial")]
    operations = [migrations.RunPython(defaults, migrations.RunPython.noop)]
