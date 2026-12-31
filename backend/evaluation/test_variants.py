import csv
from io import StringIO
from types import SimpleNamespace as Row
from unittest.mock import patch

from django.test import SimpleTestCase
from rest_framework.exceptions import ValidationError

from .legacy_v1 import clocks, recommendations
from . import adapters, variants
from .audit import ROOT
from .runner import experiment
from .scenarios import DAY, START, VARIANTS, generate, validate
from .state import Case
from .storage import spreadsheet


class VariantTests(SimpleTestCase):
    policy = Row(pk=1, review_share=20, update_share=10, **adapters.parameters())

    def item(self, i, action="review", size=10, ratio=1, due=0):
        hard = action == "task"
        return dict(case=i, key=str(i), priority="low", task=i if hard else None,
                    action=action, minutes=size, blocked=False, ratio=ratio, tier=3,
                    due=START+due*DAY, deadline=START+due*DAY, factors=[], deferrals=0,
                    created=START, commitment=False, risk={"hard":{}} if hard else {})

    def test_protection_and_duplicate(self):
        for name, expected in zip(VARIANTS, [(20,0),(0,10),(20,10)]):
            rows = [self.item(1), self.item(2,ratio=5), self.item(2,ratio=5),
                    self.item(3,"update",5), self.item(4,"update",5), self.item(5,"task",70)]
            stats = variants.allocate(rows, 100, name, self.policy, START)
            self.assertEqual((stats["aging_used"],stats["updates"]), expected)
            self.assertEqual(sum(r["bucket"]=="selected" for r in rows if r["case"]==2),1)
            if name != "v2B":
                self.assertEqual(rows[0]["case"], 2)

    def test_exception_and_release(self):
        for name in VARIANTS:
            rows = [self.item(1), self.item(2,"update",5), self.item(3,"task",100)]
            stats = variants.allocate(rows,100,name,self.policy,START)
            self.assertTrue(stats["exceptions"])
            self.assertEqual([r["case"] for r in rows if r["bucket"]=="selected"],[3])
            rows = [self.item(4,"task",100,due=1)]
            stats = variants.allocate(rows,100,name,self.policy,START)
            self.assertFalse(stats["exceptions"])
            self.assertEqual(rows[0]["bucket"], "selected")

    def test_expired_does_not_monopolize(self):
        for name in VARIANTS:
            rows = [self.item(1,"task",100,due=-2), self.item(2,"task",90,due=1)]
            variants.allocate(rows,100,name,self.policy,START)
            self.assertEqual(rows[0]["case"],2)
            self.assertEqual(rows[1]["bucket"],"overflow")

    def test_substantive_clocks(self):
        case = Case(generate(validate({}), 10)["cases"][0], self.policy)
        for i in range(2):
            case.activities.append(Row(pk=i,occurred_at=START,contact_result="not_reached",
                                       activity_type="attempted_contact"))
        case.execute(self.item(1), 1, 3, "v2C", 1)
        info = clocks.calculate(case,self.policy,START+DAY)
        self.assertEqual(info["review"]["days"],0)
        self.assertIsNone(info["constituent"]["source"])
        case.execute(self.item(2,"update",5), 2, 3, "v2C", 1)
        info = clocks.calculate(case,self.policy,START+2*DAY)
        self.assertEqual(info["review"]["days"],1)
        self.assertEqual(info["constituent"]["days"],0)

    def test_starvation_and_export(self):
        with self.assertRaises(ValidationError):
            validate(dict(review_share=95, update_share=10))
        config = validate(dict(scenario="overload", days=7, runs=1, absence=100,
                               policies=["CARE",*VARIANTS], designation="held-out"))
        with patch("evaluation.adapters.perf_counter_ns",return_value=1):
            data = experiment(config)
            self.assertEqual(data, experiment(config))
        for run in data["runs"][0]["results"].values():
            self.assertEqual(run["metrics"]["reviewed_pct"],0)
            self.assertTrue(any(d["skipped"] for d in run["allocation"]))
        records = list(csv.DictReader(StringIO(spreadsheet(data))))
        self.assertEqual(len(records),4)
        self.assertIn("held-out",records[-1]["config"])
        self.assertEqual(float(records[-1]["delta_minutes_review"]),0)
        self.assertEqual(recommendations.VERSION,"1.0")

    def test_archived_replay(self):
        import gzip
        import json
        self.assertEqual(len(list(ROOT.rglob("*.json.gz"))),10)
        with gzip.open(ROOT / "normal-1.json.gz") as f:
            old = json.load(f)
        replay = experiment(dict(old["config"],runs=1))
        for name, saved in old["runs"][0]["results"].items():
            result = replay["runs"][0]["results"][name]
            self.assertEqual(result["cases"],saved["cases"])
            for key, value in saved["metrics"].items():
                if key != "scheduling_ms":
                    self.assertEqual(result["metrics"][key],value)

