"""Small archived Phase 4D cross-section, no writes or parameter search."""
import csv
from unittest.mock import patch

from django.test import SimpleTestCase

from .runner import experiment
from .scenarios import POLICIES, VARIANTS, validate
from .study import ROOT


class LegacyTests(SimpleTestCase):
    def test_one_paired_group_per_artifact(self):
        files = sorted(ROOT.glob("*.csv"))
        self.assertEqual(len(files), 5)
        for path in files:
            with self.subTest(file=path.name), path.open(newline="") as stream:
                scenario = "overload" if path.name == "held-out-20.csv" else "normal"
                archived = [r for r in csv.DictReader(stream) if r["scenario"] == scenario][:7]
                self.assertEqual(len(archived), 7)
                config = validate(dict(scenario=scenario, runs=1, policies=list(POLICIES + VARIANTS),
                                       **{k:archived[0][k] for k in
                                          ("seed", "review_share", "update_share", "designation")}))
                with patch("care.capacity.feasibility", side_effect=AssertionError), \
                        patch("care.recommendations.generate", side_effect=AssertionError):
                    result = experiment(config)
                for row in archived:
                    name = row["policy"]
                    self.assertEqual(result["versions"][name], row["version"])
                    data = result["runs"][0]["results"][name]
                    values = dict(data["metrics"], low=data["priorities"]["low"]["reviewed_pct"])
                    for key, value in values.items():
                        if key != "scheduling_ms":
                            self.assertEqual(row[key], "" if value is None else str(value), (name, key))

