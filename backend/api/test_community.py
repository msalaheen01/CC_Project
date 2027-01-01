import json
import os
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APITestCase

from cases import models as m
from cases.services import assign_owner
from .community import ZONE, period, clusters, vectors_for, signals
from .management.commands.seed_community import populate
from .models import CommunityMark

FOLDER = Path(__file__).resolve().parents[2]/"docs"/"phase-7c"


class CommunityTests(APITestCase):
    def setUp(self):
        self.now = datetime(2026,2,10,17,tzinfo=timezone.utc)
        self.enterContext(patch("django.utils.timezone.now", return_value=self.now))
        self.actor, self.other = [get_user_model().objects.create_user(n) for n in ("Example","Other")]
        for user in (self.actor,self.other):
            user.groups.add(Group.objects.get_or_create(name="liaison")[0])
            m.StaffProfile.objects.create(user=user,display_title="Demo")
        self.client.force_authenticate(self.actor)
        self.cases = populate(self.actor, self.other.staffprofile, datetime(2026,1,1,tzinfo=ZONE))
        self.fallback = self.enterContext(patch("api.community.vectors_for",side_effect=OSError))

    def post(self, code=200, **values):
        if "group" in values:
            values.setdefault("analysis",self.analysis)
        response = self.client.post("/api/community/", values, format="json")
        self.assertEqual(response.status_code,code,response.content)
        if code == 200:
            self.assertIn("no-store", response["Cache-Control"])
        result = response.json()
        if code == 200:
            self.analysis = result["analysis"]
        if code == 200 and "group" in values:
            result["groups"] = [g for g in result["groups"] if g["key"] == values["group"]]
        return result

    def test_month_and_replay(self):
        report = self.post()
        self.assertEqual((report["prior"], report["start"],report["end"]),
                         ("2025-12-01","2026-01-01","2026-01-31"))
        self.assertFalse(report["semantic"])
        self.assertEqual(self.post(month="2026-02")["end"],"2026-02-10")
        self.post(400,month="2026-03")
        self.post(400,month="2026-13")
        self.post(400,view="live")
        cutoff = datetime(2026,3,1,4,59,tzinfo=timezone.utc)
        self.assertEqual(period({"view":"brief"},cutoff)[1].month,1)
        lighting = next(g for g in report["groups"] if g["context"]=="Fictional Wren Lighting")
        self.assertEqual((lighting["unanswered"],lighting["overdue"],lighting["reviews"]),(3,3,3))
        self.cases[15].dependencies.update(resolved_at=self.now,resolution_notes="After cutoff")
        self.assertEqual(self.post(),report)

    def test_analysis_reuse_and_month_boundaries(self):
        report = self.post()
        key = report["groups"][0]["key"]
        self.post(404, group=key, month="2025-12")
        self.post(404, group=key, analysis="not-a-valid-analysis")
        self.assertEqual(self.post(group=key)["at"],report["at"])
        self.post(group=key,action="acknowledged")
        self.assertEqual(self.fallback.call_count,1)
        self.post()
        self.assertEqual(self.fallback.call_count,2)
        self.assertEqual(self.post(month="2024-02")["end"],"2024-02-29")

    def test_older_unresolved_survive_without_distorting_trends(self):
        march = datetime(2026,3,25,12,tzinfo=timezone.utc)
        with patch("django.utils.timezone.now",return_value=march):
            report = self.post(month="2026-03")
        kite = next(g for g in report["groups"] if g["context"]=="Kite Court")
        self.assertEqual((kite["older"], kite["prior"], kite["recent"]), (5,0,0))
        self.assertIn("persistent",kite["flags"])
        self.assertNotIn("increase",kite["flags"])
        self.assertNotIn("new",kite["flags"])
        items = [dict(duplicate=i,opened=march.date() if i<4 else self.cases[1].opened_at.date(),
                      safety=False,overdue=0,unanswered=False) for i in range(9)]
        self.assertIn("increase",signals(items,march.date().replace(day=1),False))
        self.assertEqual(signals(items[4:],march.date().replace(day=1),True),["persistent"])

    def test_marks_and_access(self):
        original = self.post()
        group = next(g for g in original["groups"] if g["context"]=="Kite Court")
        key = group["key"]
        first = self.cases[10]
        self.post(404,group=key,action="exclude",case=self.cases[27].pk)
        self.assertFalse(CommunityMark.objects.exists())
        self.assertEqual(self.post(group=key,action="investigating")["groups"][0]["state"],"investigating")
        self.assertEqual(self.post(group=key,action="exclude",case=first.pk)["groups"][0]["total"],4)
        self.post(group=key,action="restore",case=first.pk)
        self.post(group=key,action="dismissed")
        self.assertFalse(first.reviews.exists() or first.activities.exists() or first.tasks.exists())
        self.other.groups.add(Group.objects.get_or_create(name="supervisor")[0])
        self.client.force_authenticate(self.other)
        self.post(404,group=key)
        self.post()
        self.assertEqual(self.post(group=key)["groups"][0]["state"],"new")
        self.analysis = original["analysis"]
        self.client.force_authenticate(self.actor)
        assign_owner(first,staff=self.other.staffprofile,assigned_by=self.actor,reason="Transfer")
        self.post(404,group=key)
        self.post(404,group=key,action="acknowledged")
        self.assertNotIn(key,str(self.post()))
        self.actor.groups.clear()
        self.post(403)
        self.client.force_authenticate(None)
        self.post(403)

    def test_visibility_before_and_after_encoding(self):
        expected = self.post()
        hidden = self.cases[27]
        self.assertNotIn(hidden.pk,[d[0] for d in self.fallback.call_args.args[0]])
        hidden.development = "Restricted"
        hidden.title = "Restricted"
        hidden.save()
        self.assertEqual(self.post(), expected)

        def transfer(docs):
            assign_owner(self.cases[1],staff=self.other.staffprofile,assigned_by=self.actor,reason="Private")
            return {}
        self.fallback.side_effect = transfer
        self.post(400)

    def test_thresholds_and_duplicate_controls(self):
        start = self.now.date()
        items = [dict(duplicate=i,opened=start,safety=False,overdue=0,unanswered=False)
                 for i in range(4)]
        self.assertFalse(signals(items[:2], start, False))
        self.assertFalse(signals(items[:3], start, True))
        self.assertIn("increase",signals(items,start,True))
        for item in items[:2]:
            item["safety"] = True
            item["unanswered"] = True
        self.assertEqual(set(signals(items[:2],start,False)),{"safety","agency"})
        for item in items:
            item["duplicate"] = 1
        self.assertFalse(signals(items,start,False))

    def test_context_permissions(self):
        def edit(i):
            url = f"/api/cases/{self.cases[i].pk}/"
            return self.client.patch(url, {"development":"Fictional Twin Court",
                                           "management":"Fictional Elm", "safety_concern":True},format="json")
        self.assertEqual(edit(27).status_code,404)
        response = edit(6)
        self.assertEqual(response.status_code,200,response.content)
        self.assertTrue(response.json()["safety_concern"])
        self.assertFalse(self.cases[6].reviews.exists())

    def test_no_chaining(self):
        class Vector(int):
            def __matmul__(self, other):
                return 1 if abs(self-other)<=1 else 0
        rows = {i:dict(category="Group",contexts=[("Development","Shared")]) for i in range(3)}
        self.assertTrue(all(len(ids)==2 for _,_,ids in clusters(rows,{i:Vector(i) for i in rows})))

    @skipUnless(os.environ.get("RUN_COMMUNITY_STUDY")=="1","Optional local model comparison")
    def test_comparison(self):
        expected = json.loads((FOLDER/"expected.json").read_text(encoding="utf-8-sig"))["groups"]
        results = {}
        for mode in ("structured","semantic"):
            if mode == "semantic":
                from . import semantic
                self.fallback.side_effect = vectors_for
                semantic._index = None
            with patch("socket.socket.connect", side_effect=AssertionError("No network")):
                times = []
                for _ in range(4):
                    start = perf_counter()
                    response = self.post()
                    times.append(round((perf_counter()-start)*1000,2))
                self.assertEqual(response["semantic"], mode=="semantic")
                proposals = []
                for group in response["groups"]:
                    rows = self.post(group=group["key"])["groups"][0]["cases"]
                    proposals.append(dict(members=sorted(int(r["number"].split("-")[1]) for r in rows),
                                          signals=group["flags"],context=group["context"]))
                hidden = self.cases[27]
                self.assertNotIn(hidden.pk, [d[0] for d in self.fallback.call_args.args[0]])
                self.assertTrue(all(27 not in g["members"] for g in proposals))
                hidden.description += " Changed restricted content."
                hidden.save()
                self.assertEqual(response,self.post())
            results[mode] = evaluate(proposals,expected,times)
        (FOLDER/"results.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf8")


def evaluate(groups, expected, times):
    overlaps = []
    for a,g in enumerate(groups):
        for b,e in enumerate(expected):
            n = len(set(g["members"]) & set(e["members"]))
            if n*2 >= max(len(g["members"]),len(e["members"])):
                overlaps.append((n,a,b))
    used, matched = set(), set()
    relevant = flags = 0
    for n,a,b in sorted(overlaps,reverse=True):
        if a in used or b in matched:
            continue
        used.add(a)
        matched.add(b)
        relevant += n
        flags += len(set(groups[a]["signals"]) & set(expected[b]["signals"]))
        groups[a]["match"] = expected[b]["name"]
    members = sum(len(g["members"]) for g in groups)
    return dict(found=len(matched),missed=len(expected)-len(matched),false=len(groups)-len(used),
                duplicates=len({a for _,a,_ in overlaps}-used),relevant=relevant,irrelevant=members-relevant,
                missed_members=sum(len(g["members"]) for g in expected)-relevant,correct_signals=flags,
                extra_signals=sum(len(g["signals"]) for g in groups)-flags,
                missed_signals=sum(len(g["signals"]) for g in expected)-flags,
                hidden_record_influence=False,ms=times,groups=groups)
