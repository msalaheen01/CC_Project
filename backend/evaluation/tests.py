import csv
import json
from io import StringIO
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APITestCase
from rest_framework.exceptions import ValidationError

from . import adapters, metrics
from .models import Experiment
from .runner import experiment
from .scenarios import generate, validate, POLICIES, SCENARIOS, DAY, START
from .state import Case

SMALL = dict(days=7, initial=4, incoming=1, runs=2)


class SimulationTests(SimpleTestCase):
    def test_same_seed_and_inputs(self):
        config = validate(SMALL)
        a = generate(config, 9)
        self.assertEqual(a, generate(config, 9))
        self.assertNotEqual(a, generate(config, 10))
        with patch("evaluation.adapters.perf_counter_ns", return_value=1):
            result = experiment(config)
            self.assertEqual(result, experiment(config))
        for run in result["runs"]:
            events = run["events"]
            self.assertEqual(events, generate(config, events["seed"]))
            for r in run["results"].values():
                self.assertEqual(len(events["cases"]), len(r["cases"]))
                for i, day in enumerate(r["timeline"]):
                    self.assertEqual(day["available"], sum(w["actual"][i] for w in events["shifts"]))
                    self.assertLessEqual(day["used"], day["available"])
                self.assertEqual(r["metrics"]["completed"] + r["metrics"]["outstanding"],
                                 len(events["cases"])*config["intensity"])

    def test_invisible_future_absence(self):
        config = validate(dict(SMALL, scenario="absence", absence=0, part_time=0))
        calendar = generate(config, 8)["shifts"][0]
        self.assertEqual(calendar["actual"][3], 0)
        self.assertEqual(adapters.planned_shifts(calendar, 0)[3].available_minutes, 240)
        self.assertEqual(adapters.planned_shifts(calendar, 3)[0].available_minutes, 0)

    def test_ties_and_policy_rules(self):
        rows = [dict(case=i, release=START, key=str(i), priority="high" if i==2 else "low",
                     minutes=10, blocked=False, deadline=START+DAY if i==3 else None)
                for i in (3,2,1)]
        for name, expected in (("FIFO", 1), ("Static", 2), ("EDF", 3)):
            adapters.dispatch(rows, name, 10, 0)
            self.assertEqual([r["case"] for r in rows if r["bucket"]=="selected"], [expected])

    def test_metrics_include_unfinished_and_never_reviewed(self):
        config = validate(dict(SMALL, absence=100, initial=1, incoming=0, days=14))
        with patch("evaluation.legacy_v1.recommendations.rank", wraps=adapters.rec.rank) as rank:
            result = experiment(config)
            self.assertTrue(rank.called)
        for run in result["runs"]:
            opened = run["events"]["cases"][0]["opened"]
            for r in run["results"].values():
                m = r["metrics"]
                self.assertEqual(m["outstanding"], 2)
                self.assertEqual(m["reviewed_pct"], 0)
                self.assertEqual(m["review_mean"], 14-opened)
                self.assertEqual(m["review_p95"], 14-opened)
                self.assertEqual(m["age"], 7-opened)
                self.assertEqual(m["max_age"], 14-opened)
                self.assertEqual(m["missed"], m["hard_due"])
                self.assertIsNone(m["utilization"])
                self.assertGreater(m["shortage"], 0)

    def test_deadline_boundary_and_censoring(self):
        spec = generate(validate(SMALL), 23)["cases"][0]
        case = Case(spec, SimpleNamespace(**adapters.parameters()))
        first, second = case.pending
        first.hard_deadline = second.hard_deadline = START+DAY
        first.finished = 1
        self.assertEqual(metrics.deadline_lags([case], 1), [])
        self.assertEqual(metrics.deadline_lags([case], 4), [0,3])
        second.finished = 2
        self.assertEqual(metrics.deadline_lags([case], 4), [0,1])

    def test_policy_dependent_response(self):
        spec = generate(validate(SMALL), 11)["cases"][0]
        case = Case(spec, SimpleNamespace(**adapters.parameters()))
        case.pending[0].inquiry = True
        case.execute(dict(task=case.pending[0].pk, minutes=15, action="task"), 2, 3, "FIFO", 1)
        case.begin(4)
        self.assertIsNone(case.dependencies[0].resolved_at)
        case.begin(5)
        self.assertEqual(case.dependencies[0].resolved_at, START+DAY*5)

    def test_bounds_and_scenarios(self):
        for scenario in SCENARIOS:
            validate(dict(scenario=scenario))
        for cfg in ({"staff":0},{"high":95},{"days":90,"initial":160,"runs":10},
                    {"policies":["CARE"]},{"seed":-1},{"title":"not supported"}):
            with self.assertRaises(ValidationError):
                validate(cfg)
        overload = experiment(validate(dict(scenario="overload", runs=1, days=12)))
        for name in POLICIES:
            r = overload["runs"][0]["results"][name]["metrics"]
            self.assertGreater(r["shortage"], 0)
            self.assertGreater(r["outstanding"], 0)


class LabTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("lab_example")
        self.user.groups.add(Group.objects.get(name="administrator"))
        self.client.force_login(self.user)

    def test_storage_replay_permissions(self):
        self.assertTrue(self.client.get("/api/session/").data["lab"])
        self.assertEqual(self.client.post("/api/lab/", {"staff":0}, format="json").status_code, 400)
        result = self.client.post("/api/lab/", SMALL, format="json")
        self.assertEqual(result.status_code, 201)
        url = f"/api/lab/{result.data['id']}/"
        self.assertEqual(self.client.get(url).json(), result.json())
        exported = json.loads(self.client.get(url+"?export=json").content)
        self.assertTrue(exported["synthetic"])
        self.assertEqual(exported["runs"], result.json()["runs"])
        self.assertNotIn(self.user.username, json.dumps(exported))
        records = list(csv.DictReader(StringIO(self.client.get(url+"?export=csv").content.decode())))
        self.assertEqual(len(records), 8)
        self.assertEqual(Experiment.objects.count(), 1)
        with override_settings(CARE_LAB=False):
            self.assertFalse(self.client.get("/api/session/").data["lab"])
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.post("/api/lab/", SMALL).status_code, 404)
            self.assertEqual(self.client.get("/api/care/daily/").status_code, 200)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.user.groups.set([Group.objects.get(name="supervisor")])
        self.assertFalse(self.client.get("/api/session/").data["lab"])
        self.assertEqual(self.client.get(url+"?export=json").status_code, 403)
        self.assertEqual(self.client.post("/api/lab/", SMALL).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get("/api/lab/").status_code, 403)

