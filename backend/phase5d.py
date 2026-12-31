"""Disposable synthetic audit. Run with the project venv, never manage.py shell."""
import getpass
import os
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Thread
from time import perf_counter
from unittest.mock import patch
from uuid import UUID

ROOT = Path(__file__).resolve().parent
DAY = timedelta(days=1)
TUE = datetime(2026, 12, 8, 15, tzinfo=timezone.utc)


def configure(folder):
    os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings"
    import django
    from django.conf import settings
    db = Path(folder).resolve() / "audit.sqlite3"
    assert db.parent.name.startswith("phase5d-") and not db.is_symlink()
    settings.DATABASES["default"]["NAME"] = db
    settings.ALLOWED_HOSTS = ["testserver", "127.0.0.1"]
    settings.CSRF_TRUSTED_ORIGINS = ["http://127.0.0.1:5195"]
    django.setup()


def seed():
    from django.core.management import call_command
    from django.contrib.auth import get_user_model
    from django.contrib.auth.models import Group
    from django.db import transaction
    from api.models import Channel, Post
    from cases import models as m
    from cases.services import assign_owner, create_case
    from correspondence.models import Message, Thread as MailThread
    from correspondence.services import log
    from correspondence.followups import classify
    call_command("migrate", verbosity=0)
    with transaction.atomic():
        profiles = []
        for name, role in [("Aster", "liaison"), ("Beech", "liaison"), ("Cedar", "supervisor")]:
            user = get_user_model().objects.create_user(name, first_name=name, password=os.environ["AUDIT_SECRET"])
            user.groups.add(Group.objects.get(name=role))
            profiles.append(m.StaffProfile.objects.create(user=user, display_title=role))
        part, full, lead = profiles
        for n in range(-2, 28):
            at = TUE+n*DAY
            for person, days, hours in [(part, (0, 2, 3), 3), (full, range(5), 7)]:
                if at.weekday() in days:
                    person.shifts.create(starts_at=at, ends_at=at+timedelta(hours=hours),
                                         available_minutes=0 if n == 8 and person == part else hours*45)
        category = m.CaseCategory.objects.create(name="Demo maintenance")
        channel = Channel.objects.get(name="General")
        agency = m.Agency.objects.create(name="Fable Repairs", abbreviation="FR")
        for i in range(1, 101):
            staff = part if i <= 60 else full
            sent = TUE-(4 if i % 2 else 12)*DAY
            case = create_case(m.Case(
                case_number=f"AUD-{i:03}", title=f"Ramp {i:03}", category=category,
                primary_constituent=m.Constituent.objects.create(
                    first_name="Sample", last_name=f"Resident{i:03}", preferred_language="English"),
                description="Fictional inspection", priority="high" if i % 5 == 1 else "low",
                opened_at=TUE-(160-i)*DAY), created_by=staff.user)
            with patch("django.utils.timezone.now", return_value=TUE):
                assign_owner(case, staff=staff, assigned_by=lead.user, reason="Tuesday intake")
            case.agency_links.create(agency=agency, relationship_type="lead", added_at=sent-DAY)
            thread = MailThread.objects.create(mailbox=staff, case=case, agency=agency,
                                               subject=f"Survey {i:03}", correspondent="crew@fable.test")
            for inbound in ([False, True] if i % 10 == 1 else [False]):
                body = "Please send fictional proof." if inbound else "Please inspect the ramp."
                local, external = "desk@office.test", thread.correspondent
                letter = Message.objects.create(
                    thread=thread, client_id=UUID(int=i*2+int(inbound)), inquiry=not inbound,
                    sender=external if inbound else local, recipient=local if inbound else external,
                    inbound=inbound, body=body, excerpt=body, sent_at=sent+DAY*int(inbound))
                log(thread, letter)
                if inbound:
                    classify(thread.messages.first().outreach, staff, dict(message=letter.pk, kind="documents"))
            Post.objects.create(author=lead, channel=channel, case=case, sent_at=TUE,
                                body=f"Check inspection {i:03}")
            if i % 4 == 0:
                case.tasks.create(staff=staff, title="Site check", task_type="other", estimated_minutes=15,
                                  created_at=TUE-DAY, actionable_at=TUE, due_at=TUE+DAY, hard_deadline=TUE+2*DAY)


def client_for(name):
    from django.contrib.auth import get_user_model
    from rest_framework.test import APIClient
    client = APIClient()
    client.force_authenticate(get_user_model().objects.get(username=name))
    return client


def snapshot(restarted):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext
    from cases.models import Case
    from correspondence.models import Outreach
    from api.models import Post
    client = client_for("Cedar")
    assert Case.objects.exclude(status="closed").count() == 100
    assert Post.objects.count() == 100
    expected = set(Outreach.objects.values_list("pk", flat=True))
    assert len(expected) == 100
    def read(path):
        connection.queries_log.clear()
        with CaptureQueriesContext(connection) as queries:
            start = perf_counter()
            result = client.get("/api/"+path)
            elapsed = perf_counter()-start
        assert result.status_code == 200, path
        print(f"{path} {elapsed*1000:.1f} ms {len(queries)} SQL", flush=True)
        return result.data
    at = TUE+10*DAY if restarted else TUE
    with patch("django.utils.timezone.now", return_value=at), patch("care.views.evaluation_time", return_value=at):
        rows = read("mail/followups/")
        assert {r["id"] for r in rows} == expected and len(rows) == 100
        assert sum(bool(r["reviews"] and not r["reviews"][0]["decision"]) for r in rows) == 10
        oldest = next(r for r in rows if r["number"] == "AUD-001")
        assert str(oldest["due"]) == "2026-12-11"
        assert str(oldest["workday"]) == ("2026-12-21" if restarted else "2026-12-14")
        assert oldest["overdue"] == (7 if restarted else 0)
        box = read("messages/")
        assert len(box["posts"]) == len(box["notices"]) == 100
        assert all(not n["acknowledged"] for n in box["notices"])
        assert read("messages/count/") == {"unread": 100, "pending": 0}
        assert read("cases/?search=AUD-001")["results"][0]["case_number"] == "AUD-001"
        found, page = set(), 1
        while True:
            part = read(f"cases/?page={page}")
            found.update(x["case_number"] for x in part["results"])
            if not part["next"]:
                break
            page += 1
        assert len(found) == 100 and "AUD-001" in found
        assert read("tasks/?status=active")["count"] == 25
        assert len(read("care/workload/")["staff"]) >= 2
        client = client_for("Aster")
        assert read("messages/count/") == {"unread": 60, "pending": 60}
        assert read("messages/summary/")["outside"] == 60
        assert read("care/daily/")["totals"]["reviews_due"] == 60
        if restarted:
            assert client.get("/api/cases/100/").status_code == 404
            print("D13 restored. AUD-001 overdue 7 days, next workday Dec 21.")
    return dict(windows=[(r["number"], r["id"], str(r["due"]), r["owner"], r["thread"],
                          [(s["id"], s["kind"], s["decision"]) for s in r["reviews"]]) for r in rows],
                notices=sorted((n["id"], n["case"], n["staff"], n["acknowledged"]) for n in box["notices"]),
                posts=sorted((p["id"], p["case"], p["unread"]) for p in box["posts"]))


def concurrent():
    from django.db import connections
    from correspondence.models import Message
    from cases.models import Agency
    barrier = Barrier(2)
    draft = dict(inbound=False, inquiry=True, body="Inspect a bench", subject="Concurrent test",
                 agency=Agency.objects.get().pk, correspondent="bench@works.test", client_id=str(UUID(int=500)))
    def run(_):
        try:
            client = client_for("Aster")
            barrier.wait(timeout=10)
            result = client.post(path, draft, format="json")
            return result.status_code, result.data.get("id") if isinstance(result.data, dict) else None
        finally:
            connections.close_all()
    path = "/api/mail/"
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, range(2)))
    assert Message.objects.filter(client_id=draft["client_id"]).count() == 1
    assert results == [(200, Message.objects.get(client_id=draft["client_id"]).thread_id)]*2, results
    print("D10 simultaneous sends", results, "one message")
    from correspondence.models import ResponseReview
    review = ResponseReview.objects.filter(window__dependency__case__case_number="AUD-011").get()
    path = f"/api/mail/followups/{review.window_id}/"
    draft = dict(operation="approve", review=review.pk, action="Collect fictional document",
                 planned=(datetime.now(timezone.utc)+3*DAY).date().isoformat())
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(code for code, _ in pool.map(run, range(2)))
    assert statuses == [200, 400], statuses
    assert review.window.dependency.casetask_set.count() == 1
    print("D10 simultaneous approvals", statuses, "one document task")


def serve(manual):
    from django.core.wsgi import get_wsgi_application
    from wsgiref.simple_server import make_server, WSGIRequestHandler
    class Quiet(WSGIRequestHandler):
        def log_message(self, *args):
            pass
    app = get_wsgi_application()

    def workday(environ, start_response):
        # Only the notice projections use the simulated Wednesday shift.
        if environ["REQUEST_METHOD"] == "GET" and environ["PATH_INFO"] in ("/api/messages/", "/api/messages/summary/"):
            with patch("api.messaging.timezone") as clock:
                clock.now.return_value = TUE+DAY
                return app(environ, start_response)
        return app(environ, start_response)

    with make_server("127.0.0.1", 8015 if manual else 0, workday, handler_class=Quiet) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            subprocess.run(["node", "phase5d.mjs", "manual" if manual else "check"],
                           cwd=ROOT.parent/"frontend", check=True,
                           env={**os.environ, "TEST_ORIGIN": f"http://127.0.0.1:{server.server_port}"})
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled.")
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    if mode in ("first", "restart", "browser", "walk", "race"):
        import json
        folder = Path(os.environ["AUDIT_TEMP"])
        configure(folder)
        manifest = folder/"snapshot.json"
        if mode == "first":
            seed()
            manifest.write_text(json.dumps(snapshot(False)))
        elif mode == "restart":
            assert manifest.read_text() == json.dumps(snapshot(True))
        elif mode == "race":
            concurrent()
        else:
            serve(mode == "walk")
    else:
        with TemporaryDirectory(prefix="phase5d-") as temp:
            password = getpass.getpass("Local fictional test password: ") if mode == "manual" else secrets.token_urlsafe(24)
            if not password:
                raise SystemExit("Provide a nonempty fictional test password.")
            for step in (["first", "walk"] if mode == "manual" else
                         ["first", "restart", "race"] if mode == "data" else ["first", "restart", "browser", "race"]):
                subprocess.run([sys.executable, __file__, step], check=True,
                               env={**os.environ, "AUDIT_TEMP": temp, "AUDIT_SECRET": password})

