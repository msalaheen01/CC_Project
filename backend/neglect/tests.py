from types import SimpleNamespace as Row
from unittest import TestCase

from care import clocks
from evaluation.scenarios import START, DAY
from evaluation import adapters
from .model import StudyCase, business_due, adjust, control
from .study import config_for, inputs, block


class ResearchTests(TestCase):
    def case(self, opened=0):
        cfg = config_for("normal",62100,"main")
        spec = inputs(cfg,"main")["cases"][0]
        spec.update(priority="low", opened=opened, interval=14, resolution_ready=100)
        return StudyCase(spec,Row(**adapters.parameters()),cfg,62100)

    def test_due_day_and_recurrence(self):
        c = self.case()
        for day in range(14):
            c.start(day)
            c.measure(day,False)
        self.assertFalse(c.gaps)
        c.start(14)
        c.measure(14,True)
        self.assertEqual(c.gaps,[[14,"RUC"]])
        c.start(15)
        c.perform(dict(action="review",minutes=10,task=None),15,0,"review")
        c.last_update = 15
        c.measure(15,True)
        c.start(29)
        c.measure(29,True)
        self.assertEqual(c.counts["neglect_spells"],2)
        self.assertEqual(c.counts["neglect"],2)

    def test_business_and_response(self):
        self.assertEqual(business_due(START+4*DAY),START+11*DAY)
        self.assertEqual(business_due(START+5*DAY),START+11*DAY)
        c = self.case()
        t = c.pending[0]
        t.inquiry = True
        c.spec["response_lag"] = 19
        c.perform(dict(action="task",minutes=10,task=t.pk),0,0,"inquiry")
        c.start(6)
        c.measure(6,True)
        self.assertFalse(c.gaps)
        c.start(7)
        c.measure(7,True)
        self.assertEqual(c.gaps,[[7,"A"]])
        c.start(8)
        c.perform(dict(action="followup",minutes=10,task=None),8,0,"follow")
        c.measure(8,True)
        c.start(15)
        self.assertEqual(c.inquiry_due,15)
        c.start(19)
        self.assertIsNone(c.inquiry_due)

    def test_wait_reason_and_conflict(self):
        c = self.case()
        c.dependencies.append(Row(resolved_at=None))
        c.perform(dict(action="review",minutes=10,task=None),1,0,"assessment")
        self.assertIn("agency report",c.history[-1]["assessment"])
        self.assertEqual(c.last_review,1)
        c.pending.clear()
        c.dependencies[0].resolved_at = START+DAY
        c.episode["ready"] = 1
        c.conflict = True
        c.resolve(2)
        self.assertFalse(c.close(3))
        c.conflict = False
        c.resolve(3)
        self.assertTrue(c.close(4))

    def test_service_target_and_attempt(self):
        c = self.case()
        c.spec["interval"] = 7
        c.cfg.update(success_pct=0,superficial_pct=0)
        c.start(7)
        info = clocks.calculate(c,Row(**adapters.parameters()),START+7*DAY)
        adjust(info,c,START+7*DAY)
        self.assertEqual(info["constituent"]["ratio"],1)
        c.perform(dict(action="update",minutes=5,task=None),7,0,"failed")
        c.measure(7,True)
        self.assertEqual(c.gaps,[[7,"U"]])
        self.assertEqual(c.counts["strict"],0)

    def test_priority_floor(self):
        policy = Row(**adapters.parameters())
        def pick(live):
            rows = [dict(key=str(i),action=action,tier=tier,minutes=size,task=i or None,
                         due=START if live else START-DAY,ratio=1,blocked=False,reason="TEST",
                         risk={"hard":{"slack":-1}},priority="low",factors=[],created=START,
                         case=i,deferrals=0,coverage=False)
                    for i,(action,tier,size) in enumerate([("review",2,10),("task",1,50)])]
            control(rows,50,"Protect",policy,START)
            return [r["action"] for r in rows if r["bucket"]=="selected"]
        self.assertEqual(pick(True),["task"])
        self.assertEqual(pick(False),["review"])

    def test_repeatability(self):
        args = ("normal",62100,"main")
        self.assertEqual(block(args)[1],block(args)[1])

