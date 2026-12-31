import json
from copy import deepcopy
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from django.core.management import call_command, CommandError
from types import SimpleNamespace as Row

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import SimpleTestCase, override_settings
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase

from .. import adapters, runner as previous, scenarios
from . import world, runner, schedule
from .metrics import obligations
from .state import EpisodeCase

SMALL = dict(engine="3.0", initial=4, incoming=1, days=14, runs=1, seed=8123,
             staff=2, part_time=0, absence=0)


def fixture(**kwargs):
    cfg = world.validate({**SMALL, **kwargs})
    events = world.generate(cfg, cfg["seed"])
    spec = events["cases"][0]
    spec.update(worker=0, opened=-14, priority="medium", resolution_ready=1, reopen=True)
    spec["tasks"] = [dict(inquiry=False, release=0, due=0, hard=0, minutes=15, promise=False)]
    return cfg, events, EpisodeCase(spec, Row(**adapters.parameters()), cfg, cfg["seed"])


class SimulationTests(SimpleTestCase):
    def test_replay_and_conservation(self):
        for timed in (False, True):
            cfg = world.validate(dict(SMALL, timed=timed, policies=world.NAMES))
            a, b = runner.experiment(cfg), runner.experiment(cfg)
            for result in (a,b):
                for data in result["runs"][0]["results"].values():
                    data.pop("timing")
                    m = data["metrics"]
                    self.assertEqual(m["episodes"],m["closed"]+m["pending_closure"]+m["unresolved"])
                    self.assertEqual(m["coverage_requests"],sum(m[k] for k in ("covered","expired","uncovered","denied")))
                    for kind in ("hard","promise","ordinary"):
                        self.assertEqual(m[kind+"_due"],sum(m[kind+"_"+k] for k in ("unfinished","late","on_time")))
                    actions = {h["id"]:h for c in data["cases"] for h in c["history"] if "id" in h}
                    self.assertEqual(len(actions), m["actions"])
                    for shift in data["allocation"]:
                        self.assertEqual(shift["used"],sum(actions[k]["minutes"] for k in shift["actions"]))
                        self.assertGreaterEqual(shift["unused"],0)
                        self.assertEqual(shift["used"]+shift["unused"],shift["available"])
            self.assertEqual(a,b)

    def test_manifest_and_legacy_isolation(self):
        config = world.validate(SMALL)
        manifest = runner.experiment(config)["manifest"]
        runner.check_manifest(config, manifest)
        with self.assertRaises(ValidationError):
            runner.check_manifest(config, dict(manifest, source="changed"))
        with self.assertRaises(ValidationError):
            runner.check_manifest(config, dict(manifest, inputs=[]))
        self.assertEqual(world.validate(dict(engine="2.0")), scenarios.validate({}))
        with self.assertRaises(ValidationError):
            world.validate(dict(engine="2.0", coverage=True))

    def test_withdrawals_and_zero_lag(self):
        cfg = world.validate(dict(SMALL, withdraw_pct=100, reopen_pct=0, closure_lag=0, incoming=0))
        data = runner.experiment(cfg)["runs"][0]["results"]["CARE11"]
        self.assertEqual(data["metrics"]["cancelled"],8)
        self.assertEqual(data["metrics"]["closed"],4)
        self.assertEqual(data["metrics"]["pending"],0)
        self.assertTrue(all(j["reason"] and j["cancelled"]==j["release"] for j in data["obligations"]))
        for c in data["cases"]:
            ep = c["episodes"][0]
            self.assertEqual(ep["closed"],ep["resolved"])

    def test_parity(self):
        cfg = world.validate(dict(SMALL, profile="parity", policies=scenarios.POLICIES+scenarios.VARIANTS))
        legacy = scenarios.validate(dict({k:v for k,v in SMALL.items() if k!="engine"},policies=cfg["policies"]))
        old = previous.experiment(legacy)["runs"][0]
        new = runner.experiment(cfg)["runs"][0]
        self.assertEqual(old["events"], new["events"])
        for name, result in new["results"].items():
            for k, original in (("age","age"),("used","used"),("pending","outstanding"),
                                ("reviewed_pct","reviewed_pct"),("hard_missed_pct","missed_pct"),
                                ("max_delay","max_delay"),("actions","actions")):
                self.assertEqual(result["metrics"][k], old["results"][name]["metrics"][original],(name,k))
            for c, other in zip(result["cases"],old["results"][name]["cases"],strict=True):
                def trace(case):
                    return [(h["day"], h["action"], h.get("task")) for h in case["history"]]
                self.assertEqual(trace(c),trace(other))

    def test_independent_inputs(self):
        a = world.validate(SMALL)
        b = world.validate(dict(SMALL, profile="stress", success_pct=0))
        worlds = [world.generate(c,99) for c in (a,b)]
        self.assertNotEqual(worlds[0],worlds[1])
        for event in worlds:
            for c in event["cases"]:
                for task in c["tasks"]:
                    task.pop("promise")
                    task.pop("hard")
        self.assertEqual(*worlds)
        for bad in (dict(hard_pct=86),dict(superficial_pct=6),dict(profile="parity",bundle=True),
                    dict(engine="4"),dict(bundle_minutes=20)):
            with self.assertRaises(ValidationError):
                world.validate({**SMALL, **bad})

    def test_resolution_and_reopen(self):
        _,_,c = fixture()
        self.assertTrue(c.start(1))
        self.assertIsNone(c.episode["resolved"])
        c.pending.clear()
        c.dependencies.append(Row(resolved_at=None))
        c.resolve(1)
        self.assertIsNone(c.episode["resolved"])
        c.dependencies[0].resolved_at = scenarios.START
        c.finish(1)
        self.assertEqual(c.episode["resolved"],1)
        self.assertFalse(c.start(2))
        self.assertFalse(c.start(4))
        self.assertTrue(c.start(5))
        self.assertEqual((c.last_review,c.last_update),(5,5))
        self.assertEqual(c.episodes[0]["active_days"],1)
        self.assertEqual(len(c.pending),1)
        self.assertEqual(c.episode["active_days"],1)

    def test_bundle_and_retry(self):
        for success, superficial, expected in ((0,0,"failed"),(0,100,"non_substantive"),(100,0,"confirmed")):
            cfg,events,c = fixture(success_pct=success,superficial_pct=superficial)
            c.pending.clear()
            c.start(0)
            policy = Row(pk=1, **adapters.parameters())
            rows,_,_ = schedule.work({c.pk:c},events,cfg,policy,"CARE11",0)
            self.assertEqual(rows[0]["used"],10)
            self.assertEqual(len(c.history),1)
            self.assertEqual(c.history[0]["contact"],expected)
            self.assertEqual(len(c.reviews),1)
            self.assertEqual(c.last_update,0 if success else -14)
            c.finish(0)
            self.assertEqual(c.area,.5 if success else 14.5)
            self.assertEqual(len(c.activities),int(bool(success)))

    def test_authorized_grant(self):
        cfg,events,c = fixture()
        events["shifts"][0]["actual"][0] = 0
        budgets = [0,240]
        task = c.pending[0]
        groups, grants, _ = schedule.route([c],budgets,0,cfg)
        self.assertEqual(sum(len(g[c]) for g in groups),1)
        grant = grants[task.pk]["grant"]
        self.assertFalse(schedule.authorized(grant,c,task,1,1,budgets))
        for change in (dict(case=99),dict(role="inactive"),dict(active=False),dict(approved_by="liaison")):
            self.assertFalse(schedule.authorized({**grant,**change},c,task,1,0,budgets))
        events["staff"][1]["active"] = False
        self.assertEqual(schedule.route([c],budgets,0,cfg,events["staff"])[2][0]["status"],"uncovered")
        events["staff"][1]["active"] = True
        self.assertEqual(schedule.route([c],budgets,0,dict(cfg,coverage=False))[2][0]["status"],"denied")
        self.assertEqual(schedule.route([c],[0,0],0,cfg)[2][0]["status"],"uncovered")
        c.start(0)
        ledger,log,_ = schedule.work({c.pk:c},events,cfg,Row(pk=1,**adapters.parameters()),"CARE11",0)
        self.assertEqual(log[0]["status"],"performed")
        self.assertEqual([x["used"] for x in ledger],[0,15])
        self.assertEqual(c.worker,0)
        self.assertFalse(schedule.authorized(grant,c,task,1,0,budgets))

    def test_censoring(self):
        cfg,_,case = fixture()
        a = case.pending[0]
        b = deepcopy(a)
        b.pk, b.finished = 99, 3
        m,_ = obligations([a,b],10,cfg)
        self.assertEqual((m["hard_completed_late_days"],m["hard_unfinished_days"]),(3,10))
        self.assertEqual(m["hard_recovery_pct"],50)
        self.assertIsNone(m["promise_missed_pct"])


@override_settings(CARE_LAB=True)
class LabTests(APITestCase):
    def test_export_replay(self):
        with TemporaryDirectory() as folder:
            config = Path(folder) / "config.json"
            config.write_text(json.dumps(SMALL))
            call_command("evaluate_care", config=config, output=Path(folder), stdout=StringIO())
            saved = next(Path(folder).glob("*.manifest.json"))
            call_command("evaluate_care", config=saved, output=Path(folder), stdout=StringIO())
            manifests = [json.loads(p.read_text()) for p in Path(folder).glob("*.manifest.json")]
            self.assertEqual(len(manifests),2)
            self.assertEqual(*manifests)
            with self.assertRaises(CommandError):
                call_command("evaluate_care", config=saved, seed=1, stdout=StringIO())

    def test_v3_storage_permissions(self):
        user = get_user_model().objects.create_user("example_sim")
        user.groups.add(Group.objects.get(name="administrator"))
        self.client.force_login(user)
        response = self.client.post("/api/lab/",SMALL,format="json")
        self.assertEqual(response.status_code,201)
        data = response.json()
        url = f"/api/lab/{data['id']}/"
        self.assertEqual(data,self.client.get(url).json())
        self.assertIn(b"episodes-1",self.client.get(url+"?export=csv").content)
        self.assertEqual(data["manifest"],self.client.get(url+"?export=json").json()["manifest"])
        user.groups.set([Group.objects.get(name="supervisor")])
        self.assertEqual(self.client.get(url).status_code,403)
        self.assertEqual(self.client.post("/api/lab/",SMALL,format="json").status_code,403)

