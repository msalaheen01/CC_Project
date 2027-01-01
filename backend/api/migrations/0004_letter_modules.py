from django.db import migrations


def convert_letters(apps, schema_editor):
    letters = apps.get_model("api", "Letter").objects.using(schema_editor.connection.alias)
    for letter in letters.iterator():
        content = letter.content
        if "facts" not in content:
            continue
        # Retain original snapshots for audit. Only previously included text
        # moves into modules, so regeneration cannot publish unverified notes.
        facts = content.pop("facts")
        for module in content["modules"]:
            included = [f["text"].strip() for f in facts
                        if f["verified"] and f["module"] == module["title"]]
            if included:
                module["text"] = " ".join(filter(None, [module["text"].strip(), *included]))
        letter.serial += 1
        letter.save(using=schema_editor.connection.alias, update_fields=["content", "serial"])


class Migration(migrations.Migration):
    dependencies = [("api", "0003_letter_letterevent")]
    operations = [migrations.RunPython(convert_letters)]
