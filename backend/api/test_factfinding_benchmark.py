"""Independent fictional exercise, in an isolated Django test database."""
import json
import os
from datetime import timedelta
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from unittest import skipUnless

from rest_framework.test import APITestCase
from cases import models as m
from cases.services import assign_owner, change_status
from . import test_intelligence as fixtures

TITLES = [
    "Roof leak during storms", "Roof leak during storms", "No leak, window stuck",
    "Rainwater dripping through ceiling", "Leak and mold in hall", "Leaking sink pipe",
    "Leak ruled out, faucet squeaks", "Water escaping from pipe",
    "Mold by vent", "Mold behind fridge", "No mold found", "Fungal growth on wall",
    "Mold plus pest complaint", "Mold on ceiling", "Broken mailbox", "Black mildew in tub",
    "Trash left outside", "Missed trash pickup", "Trash collected normally, bench broken",
    "Garbage piling up", "Trash attracts pests", "Bags of refuse left", "Trash bin overflow",
    "Trash bin overflow", "Noise from generator", "Noise from drums", "Noise not an issue",
    "Loud music at midnight", "Noise by loading dock", "Construction noise",
    "No noise, damaged floor", "Blaring speakers",
    "Pests in cabinets", "Pest infestation", "No pests, damaged wall", "Roaches in bathroom",
    "Rats in basement", "Pests around bins", "Mold and leak", "Trash and pests",
]
PLACES = ["12 Reed Road", "112 Reed Road", "Cedar Court", "Cedar Court East"]
# Independent expected parameters and eligible case numbers. IDs 39 and 40 are hidden.
QUESTIONS = [
    ("How many leak complaints at 12 Reed Road?", {"query":"leak","address":"12 reed road"}, [1,5]),
    ("Show leak complaints", {"query":"leak"}, [1,2,4,5,6,8]),
    ("Which buildings have the most mold complaints?", {"query":"mold"}, [5,9,10,12,13,14,16]),
    ("Monthly trends for trash cases", {"query":"trash"}, [17,18,20,21,22,23,24]),
    ("Show noise cases by building", {"query":"noise"}, [25,26,28,29,30,32]),
    ("Count pest complaints", {"query":"pest"}, [13,21,33,34,36,37,38]),
    ("Show closed noise cases", {"query":"noise","status":"closed"}, [25,30]),
    ("Show unresolved mold complaints at Cedar Court East",
     {"query":"mold","unresolved":"1","address":"cedar court east"}, [12,16]),
    ("Show new pest cases from 2025-01-08 to 2025-01-12",
     {"query":"pest","status":"new","start":"2025-01-08","end":"2025-01-12"}, [33,34,36,37,38]),
    ("Count cases with overdue agency follow-ups", {"agency":"1"}, [6,12,18,24]),
    ("Cases with neglected reviews at Cedar Court", {"review":"1","address":"cedar court"}, [3,7,11,19,23,27,31]),
    ("Cases assigned to test_intel", {"staff":"1"}, [2,7]),
]
AMBIGUOUS = ["Recent noise complaints", "Cases at that building", "Mold or trash cases",
             "Issues assigned to Jones", "Urgent leak complaints"]


def truth(ids):
    return dict(total=len(ids), unresolved=sum(i%10 != 0 for i in ids),
                closed=sum(i%5 == 0 for i in ids), resolved=sum(i%10 == 0 for i in ids),
                agency=sum(i in (6,12,18,24) for i in ids),
                review=sum(i <= 32 and i%5 != 0 for i in ids))


@skipUnless(os.environ.get("RUN_FINDING_STUDY") == "1", "Optional local model benchmark")
class Study(APITestCase):
    setUp = fixtures.IntelligenceTests.setUp
    def create(self, **values):
        if values:
            return fixtures.IntelligenceTests.create(self, **values)
        return None

    def call(self, url, **params):
        response = self.client.post("/api/"+url+"/", params, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_study(self):
        self.person.addresses.create(address_line_1=PLACES[0], city="Bay", state="NY",
                                     postal_code="00000", valid_from=self.now.date())
        agency = m.Agency.objects.create(name="Fictional Works", abbreviation="FW")
        lookup = {}
        for i, title in enumerate(TITLES, 1):
            opened = self.now - timedelta(days=i+10 if i<=32 else 2)
            case = self.create(title="Service request", description=title, opened_at=opened,
                               case_number=f"FIND-{i}", issue_location=PLACES[(i-1)%4])
            lookup[case.pk] = i
            if i in (2,7,39,40):
                assign_owner(case, staff=(self.user if i<39 else self.other).staffprofile,
                             assigned_by=self.user, reason="Fixture")
            if i%5 == 0:
                change_status(case, to_status="closed", changed_by=self.user, reason="Example",
                              outcome="resolved" if i%10==0 else "unresolved")
            if i in (6,12,18,24):
                case.dependencies.create(party="agency", agency=agency, created_at=opened,
                                         description="Waiting")
        for text in AMBIGUOUS:
            self.assertEqual(self.client.post("/api/intelligence/question/", {"question":text},
                                              format="json").status_code,400)
        results = {"clarified":AMBIGUOUS}
        for mode in ("keyword","semantic","hybrid"):
            runs = []
            for question, expected, ids in QUESTIONS:
                before = perf_counter()
                parsed = self.call("intelligence/question",question=question)["filters"]
                if "staff" in expected:
                    expected = {"staff":str(self.user.staffprofile.pk)}
                self.assertEqual(parsed,expected)
                filters = dict(parsed,question=question,mode=mode)
                found = self.call("intelligence",**filters)
                elapsed = round((perf_counter()-before)*1000,2)
                self.assertFalse(found["warning"])
                self.assertEqual(found["pages"],1)
                got = [lookup[r["id"]] for r in found["rows"]]
                self.assertFalse(set(got) & {39,40})
                self.assertEqual(found["counts"],truth(got))
                # Oracle correction measures effort assuming staff know all omissions.
                draft = self.call("findings",filters=filters,token=found["token"])
                path = f"findings/{draft['id']}"
                removed = [r["id"] for r in found["rows"] if lookup[r["id"]] not in ids]
                missed = sorted(set(ids)-set(got))
                for i in missed:
                    draft = self.call(path,revision=draft["revision"],number=f"FIND-{i}",excluded=removed,notes="")
                final = self.call(path,revision=draft["revision"],excluded=removed,notes="",finish=True)
                self.assertEqual(final["counts"],truth(ids))
                self.assertEqual(sorted(lookup[k] for k in final["included"]),sorted(ids))
                hits = len(set(ids)&set(got))
                errors = [abs(found["counts"][key]-v) for key,v in truth(ids).items()]
                runs.append(dict(question=question,filters=parsed,expected=ids,found=got,ms=elapsed,
                                 precision=hits/max(1,len(got)),recall=hits/len(ids),exact=errors.count(0),
                                 error=sum(errors),removed=len(removed),added=missed,counts=found["counts"],
                                 reviewed=final["counts"]))
            summary = dict(precision=mean(r["precision"] for r in runs),recall=mean(r["recall"] for r in runs),
                           median_ms=median(r["ms"] for r in runs),max_ms=max(r["ms"] for r in runs),
                           inspected=sum(len(r["found"]) for r in runs),added=sum(len(r["added"]) for r in runs),
                           removed=sum(r["removed"] for r in runs),exact=sum(r["exact"] for r in runs),
                           mae=sum(r["error"] for r in runs)/(6*len(runs)))
            results[mode] = dict(summary=summary,runs=runs)
            print(mode,summary)
        path = Path(__file__).resolve().parents[2]/"docs"/"phase-7b"/"results.json"
        path.write_text(json.dumps(results,indent=2)+"\n",encoding="utf8")

