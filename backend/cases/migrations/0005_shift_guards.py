"""Guard new SQLite writes without deleting or rewriting pre-existing shifts."""
from django.db import migrations


def install(apps, schema_editor):
    if schema_editor.connection.vendor != "sqlite":
        return
    for operation in ("INSERT", "UPDATE"):
        exclude = "AND s.id <> OLD.id" if operation == "UPDATE" else ""
        # Django stores UTC datetimes in sortable ISO form. SQLite's Julian
        # dates have millisecond precision. Model and read checks use timedelta.
        schema_editor.execute(f"""
            CREATE TRIGGER cases_shift_guard_{operation}
            BEFORE {operation} ON cases_workshift
            FOR EACH ROW
            BEGIN
                SELECT RAISE(ABORT, 'Invalid work shift capacity')
                WHERE julianday(NEW.starts_at) IS NULL OR julianday(NEW.ends_at) IS NULL
                   OR typeof(NEW.available_minutes) <> 'integer'
                   OR NEW.available_minutes * 60 >
                      (julianday(NEW.ends_at) - julianday(NEW.starts_at)) * 86400 + 0.001;
                SELECT RAISE(ABORT, 'Overlapping work shifts')
                WHERE EXISTS (
                    SELECT 1 FROM cases_workshift s
                    WHERE s.staff_id = NEW.staff_id {exclude}
                      AND s.starts_at < NEW.ends_at AND NEW.starts_at < s.ends_at
                );
            END
        """)


def uninstall(apps, schema_editor):
    if schema_editor.connection.vendor == "sqlite":
        for operation in ("INSERT", "UPDATE"):
            schema_editor.execute(f"DROP TRIGGER IF EXISTS cases_shift_guard_{operation}")


class Migration(migrations.Migration):
    dependencies = [("cases", "0004_caseactivity_dependency_caseactivity_evidence_and_more")]
    operations = [migrations.RunPython(install, uninstall)]

