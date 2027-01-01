"""Read-only case analytics and permission-scoped report snapshots."""
import calendar
import hashlib
import json
import re
from datetime import date
from math import ceil
from types import SimpleNamespace

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Q, Prefetch, prefetch_related_objects
from django.db.models.functions import TruncMonth
from django.http import Http404
from django.utils import timezone
from rest_framework import serializers as s
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from cases import models as m
from care.models import SchedulingPolicy
from .access import visible_cases, role
from .intelligence import (Filters, Intelligence, PAGE, ZONE, VARIANTS, rank_documents,
                           summarize, tokens, contains)
from .models import Finding
from .serializers import Strict

DEFINITIONS = (
    "Cases, not unique people, households or incidents. Opened dates and months use New York time, "
    "inclusive. Only populated months appear. Open or unresolved includes new, open and closed "
    "with unresolved or partial outcome. Resolved requires a recorded resolved closure. "
    "Agency counts a case once if any active agency follow-up is past due. Review counts nonclosed "
    "cases at or beyond the CARE meaningful review interval. Groups use recorded issue location. "
    "Search and manual review can miss relevant cases or include unrelated ones. "
    "Coverage of the district is unknown."
)


def reply(**values):
    return Response(values, headers={"Cache-Control": "private, no-store"})


class Parameters(Filters):
    question = s.CharField(max_length=320, allow_blank=True, default="")
    location = s.ChoiceField(choices=["issue", "residence"], default="issue")
    address = s.CharField(max_length=255, allow_blank=True, default="")
    unresolved = s.BooleanField(default=False)
    agency = s.BooleanField(default=False)
    review = s.BooleanField(default=False)


def interpret(question, today, staff, categories):
    """Consume a small grammar. Residual topics must be simple noun phrases."""
    text = " ".join(question.lower().strip(" ?.").split())
    if not text or re.search(r"\b(?:nearby|recently|recent|yesterday|today|tomorrow|last year|this year|last week|this week|except|excluding|priority|urgent|within|more than|less than|instead of|not|without|either|or)\b", text):
        if re.search(r"\b(recent|recently|yesterday|today|tomorrow|last year|this year|last week|this week)\b", text):
            raise ValidationError("Which dates do you mean? Set Opened from and Opened through below, "
                                  "or ask for the last three months.")
        if "nearby" in text:
            raise ValidationError("Which building? Enter its exact name or address under Building or address.")
        raise ValidationError("Try one topic at a time, such as 'Show heating complaints'. "
                              "Use the filters below for supported conditions.")
    result = {}

    def take(pattern):
        nonlocal text
        found = re.search(r"\b(?:" + pattern + r")\b", text)
        if found:
            text = (text[:found.start()] + " " + text[found.end():]).strip()
        return found

    def resolve(values, name, kind):
        hits = [k for k, v in values.items() if v.lower() == name.strip()]
        if len(hits) != 1:
            raise ValidationError(f"Which {kind} do you mean? Choose a single match from the filters below.")
        return hits[0]

    take(r"^(?:how many|count|show(?: me)?|find|monthly (?:volume|trend)s?(?: of| for)?|"
         r"breakdown (?:of|for)|which buildings have the most)")
    take(r"by (?:month|category|status|building|issue location)$")
    take(r"have we received")
    if take(r"(?:from )?(?:the )?last month"):
        first = today.replace(day=1)
        previous = date.fromordinal(first.toordinal()-1)
        result.update(start=previous.replace(day=1), end=previous)
    elif match := take(r"(?:from )?(?:the )?last (one|two|three|six|twelve|\d{1,2}) months?"):
        value = match[1]
        n = int(value) if value.isdigit() else dict(one=1, two=2, three=3, six=6, twelve=12)[value]
        if not n:
            raise ValidationError("Choose a positive month range.")
        year, month = divmod(today.year * 12 + today.month - 1 - n, 12)
        result.update(start=date(year, month+1, min(today.day, calendar.monthrange(year, month+1)[1])),
                      end=today)
    elif match := take(r"(?:from|between) (\d{4}-\d\d-\d\d) (?:to|through|and) (\d{4}-\d\d-\d\d)"):
        result.update(start=match[1], end=match[2])
    if take(r"(?:(?:have|with) )?overdue agency follow[- ]?ups?"):
        result["agency"] = True
    if take(r"(?:(?:have|with) )?(?:neglected|overdue) (?:case |meaningful )?reviews?"):
        result["review"] = True
    if match := take(r"assigned to (.+?)(?= at |$)"):
        result["staff"] = resolve(staff, match[1], "assigned staff member")
    if match := take(r"in (?:the )?(?:recorded )?category (.+?)(?= at |$)"):
        result["category"] = resolve(categories, match[1], "category")
    if match := take(r"at (.+)$"):
        if re.search(r"\b(and|or|except|since|before|after|from|with|near|last|in|excluding|at|during|this|between|for|by|assigned|overdue)\b", match[1]):
            raise ValidationError("Specify one exact issue location and use Filters for other constraints.")
        if match[1] in ("that building", "the building", "this building", "my building", "home"):
            raise ValidationError("Which issue location? Enter the complete building name or address.")
        result["address"] = match[1]
    if re.search(r"\b(?:open|closed|new|unresolved)\b.*\b(?:open|closed|new|unresolved)\b", text):
        raise ValidationError("Specify one case status.")
    if match := take("open|closed|new|unresolved"):
        if match[0] == "unresolved":
            result["unresolved"] = True
        else:
            result["status"] = match[0]
    take("cases?|complaints?|reports?")
    topic = " ".join(text.replace("-related", "").split())
    if topic and any(topic == v.lower() for v in categories.values()):
        if "category" in result:
            raise ValidationError("Choose one recorded category.")
        result["category"] = resolve(categories, topic, "category")
    elif topic:
        if (not re.fullmatch(r"[a-z]+(?:[- ][a-z]+){0,3}", topic)
                or re.search(r"\b(and|or|by|at|in|to|without|with|except|only|not|no|since|during|over|"
                             r"before|after|from|recent\w*|last|this|today|yesterday|near|around|between|"
                             r"open|closed|new|unresolved|resolved|assigned|neglected|overdue|excluding|"
                             r"my|our|here|there|most|which|how|when|where|why|urgent|priority|more|less|"
                             r"days?|months?|years?|weeks?|than|all|those|them|that|these)\b", topic)):
            raise ValidationError("Try a short topic such as 'heating' and select the dates, status or location below.")
        result["query"] = topic
    if not result and not re.search(r"\b(cases?|reports?|complaints?)\b", question.lower()):
        raise ValidationError("Specify a topic or ask for cases.")
    return result


class Questions(APIView):
    def post(self, request):
        if not isinstance(request.data, dict) or set(request.data) != {"question"}:
            raise ValidationError("Submit one question and edit other filters after interpretation.")
        question = s.CharField(max_length=320).run_validation(request.data["question"])
        today = timezone.localdate(timezone.now(), ZONE)
        _, staff, categories, _ = Intelligence().candidates(request, dict(number="", name="", address=""), today)
        params = interpret(question, today, staff, categories)
        form = Parameters(data=params)
        form.is_valid(raise_exception=True)
        return reply(filters={k: "1" if v is True else str(v) for k, v in params.items()})


def rows_for(cases, now):
    prefetch_related_objects(
        cases, Prefetch("status_events", queryset=m.CaseStatusEvent.objects.only(
            "case_id", "changed_at", "from_status", "to_status", "outcome")),
        Prefetch("reviews", queryset=m.CaseReview.objects.only("case_id", "reviewed_at")),
        Prefetch("activities", queryset=m.CaseActivity.objects.only(
            "case_id", "occurred_at", "activity_type", "direction", "contact_result", "evidence",
            "dependency_id")), "dependencies")
    policy = SchedulingPolicy.objects.last()
    return [dict(**summarize(c, policy, now), location=c.issue_location) for c in cases]


def unresolved(row):
    return row["status"] != "closed" or row["outcome"] in ("unresolved", "partially_resolved")


def statistics(rows):
    qs = m.Case.objects.filter(pk__in=[r["id"] for r in rows])

    def flagged(predicate):
        return Count("pk", filter=Q(pk__in=[r["id"] for r in rows if predicate(r)]))

    counts = qs.aggregate(total=Count("pk"), closed=Count("pk", filter=Q(status="closed")),
                          unresolved=flagged(unresolved), resolved=flagged(lambda r: r["outcome"] == "resolved"),
                          agency=flagged(lambda r: r["agency_due"]), review=flagged(lambda r: r["review_due"]))

    def groups(field, monthly=False):
        source = qs.annotate(month=TruncMonth("opened_at", tzinfo=ZONE)) if monthly else qs
        order = [field] if monthly else ["-n", field]
        grouped = source.values(field).annotate(n=Count("pk")).order_by(*order)
        return [[r[field].strftime("%Y-%m") if monthly else r[field] or "(Unrecorded)", r["n"]] for r in grouped]

    return dict(counts=counts, groups={"Opened by month": groups("month", True),
                "Recorded category": groups("category__name"), "Status": groups("status"),
                "Issue location": groups("issue_location")}, definitions=DEFINITIONS)


def digest(value):
    return hashlib.sha256(json.dumps(value, default=str, sort_keys=True).encode()).hexdigest()


def fingerprint(cases, rows, residence=False):
    def addresses(case):
        if not residence:
            return []
        return sorted((a.pk, a.address_line_1, a.address_line_2, a.city, a.state,
                       a.postal_code, a.valid_from, a.valid_until)
                      for a in case.primary_constituent.addresses.all())

    return digest([(c.pk, c.updated_at, c.description, c.primary_constituent_id, c.priority, addresses(c),
                    [o.staff_id for o in c.current], r) for c, r in zip(cases, rows)])


def location_matches(case, f, today):
    if not f["address"]:
        return True
    if f["location"] == "residence":
        return any(a.valid_from <= today and (not a.valid_until or a.valid_until >= today)
                   and contains(" ".join((a.address_line_1, a.address_line_2, a.city, a.state, a.postal_code)),
                                f["address"], VARIANTS) for a in case.primary_constituent.addresses.all())

    def exact(text):
        return [VARIANTS.get(w, w) if w in ("st", "ave", "rd", "blvd", "ln") else w for w in tokens(text)]
    return bool(tokens(f["address"])) and exact(case.issue_location) == exact(f["address"])


def scope(request, f, today):
    cases, staff, categories, docs = Intelligence().candidates(request, {**f, "address": ""}, today)
    docs = [d for d in docs if location_matches(cases[d[0]], f, today)]
    return cases, staff, categories, docs


def refresh(request):
    user = get_user_model().objects.filter(pk=request.user.pk, is_active=True).first()
    request.role = role(user) if user else None
    if not request.role:
        raise PermissionDenied()


class Overview(APIView):
    def post(self, request):
        return self.search(request, request.data)

    def search(self, request, data, creation=None):
        form = Parameters(data=data)
        form.is_valid(raise_exception=True)
        f = form.validated_data
        now = timezone.now()
        today = timezone.localdate(now, ZONE)
        mode = f["mode"] if f["query"] else "keyword"
        warning = ""
        original = scores = None
        if mode != "keyword":
            original = scope(request, f, today)[-1]
            try:
                from .semantic import local_index
                scores = local_index().scores(original, f["query"])
            except Exception:
                mode = "keyword"
                warning = "Local similarity unavailable. Showing keyword results."
        with transaction.atomic():
            refresh(request)
            cases, staff, categories, docs = scope(request, f, today)
            if original is not None and original != docs:
                mode = "keyword"
                warning = "Cases changed. Showing current keyword results."
            ranked = rank_documents(docs, f["query"], mode, scores)
            rows = rows_for([cases[k] for k, _ in ranked], now)
            hits = []
            for row, (_, reasons) in zip(rows, ranked):
                if ((not f["agency"] or row["agency_due"]) and (not f["review"] or row["review_due"])
                        and (not f["unresolved"] or unresolved(row))):
                    hits.append({**row, "reasons": reasons})
            pages = max(1, ceil(len(hits)/PAGE))
            page = min(f["page"], pages)
            ids = [r["id"] for r in hits]
            method = mode if f["query"] else "structured"
            plain = [{k:v for k,v in hit.items() if k != "reasons"} for hit in hits]
            stamp = fingerprint([cases[k] for k in ids], plain, f["location"] == "residence")
            token = digest([method, form.data, stamp])
            if creation is not None:
                if creation["token"] != token:
                    raise ValidationError("Matches changed. Run the search again first.")
                return start(request, creation, ids, stamp, method, now)
            return reply(mode=mode, method=method, warning=warning, **statistics(hits),
                         token=token,
                         rows=hits[(page-1)*PAGE:page*PAGE], page=page, pages=pages,
                         staff=staff, categories=categories, at=now)


class Create(Strict, s.Serializer):
    filters = s.DictField(child=s.CharField(allow_blank=True))
    token = s.CharField(max_length=64)
    reviewer = s.IntegerField(min_value=0, default=0)


class Update(Strict, s.Serializer):
    revision = s.IntegerField()
    excluded = s.ListField(child=s.IntegerField(min_value=1))
    notes = s.CharField(max_length=6000, allow_blank=True)
    number = s.CharField(max_length=32, allow_blank=True, default="")
    finish = s.BooleanField(default=False)


def allowed(user, ids):
    scope = SimpleNamespace(user=user, role=role(user))
    return bool(scope.role and visible_cases(scope).filter(pk__in=ids).count() == len(ids))


def start(request, data, ids, stamp, method, now):
    reviewer = request.user
    if data["reviewer"]:
        from .messaging import member
        reviewer = member(data["reviewer"]).user
        if not allowed(reviewer, ids):
            raise ValidationError("Choose a reviewer who can access every candidate.")
    filters = data["filters"].copy()
    question = filters.pop("question", "")
    filters.pop("page", None)
    if filters.get("address"):
        filters.setdefault("location", "issue")
    report = Finding.objects.create(creator=request.user, reviewer=reviewer, created=now,
                                    filters=filters, question=question, method=method,
                                    candidates=ids, fingerprint=stamp)
    if reviewer != request.user and hasattr(request.user, "staffprofile"):
        from .messaging import send
        send(request, request.user.staffprofile, dict(recipient=data["reviewer"], mentions=[],
             body=f"Fact-finding review #{report.pk} assigned to you. Open Case Intelligence."))
    return detail(request, report, now)


def status(report):
    if report.reviewed:
        return "Reviewed"
    return "Draft" if report.revision == 1 else "In review"


def records(request, report, now):
    ids = report.candidates + report.added
    qs = visible_cases(request).filter(pk__in=ids).select_related("category").prefetch_related(
        Prefetch("ownerships", queryset=m.CaseOwnership.objects.filter(ended_at=None), to_attr="current"))
    residence = report.filters.get("location") == "residence"
    if residence:
        qs = qs.prefetch_related("primary_constituent__addresses")
    cases = {c.pk: c for c in qs}
    if len(cases) != len(ids):
        raise Http404
    ordered = [cases[k] for k in ids]
    rows = rows_for(ordered, now)
    return rows, fingerprint(ordered, rows, residence)


def detail(request, report, now, export=False, update=None):
    rows, stamp = records(request, report, now)
    editable = request.user == report.reviewer and not report.reviewed
    if update:
        if not editable:
            raise PermissionDenied()
        if report.revision != update["revision"] or update["finish"] and stamp != report.fingerprint:
            raise ValidationError("Records changed. Reload and save a draft before completing review.")
        if not set(update["excluded"]) <= {r["id"] for r in rows}:
            raise ValidationError("Invalid selection.")
        if update["number"]:
            if update["finish"]:
                raise ValidationError("Add and inspect the case before saving a reviewed report.")
            case = visible_cases(request).filter(case_number__iexact=update["number"]).first()
            if not case or case.pk in report.candidates + report.added:
                raise ValidationError("Case unavailable or already listed.")
            report.added.append(case.pk)
            rows, stamp = records(request, report, now)
        report.excluded = sorted(set(update["excluded"]))
        report.notes = update["notes"]
        report.revision += 1
        report.fingerprint = stamp
        if update["finish"]:
            report.reviewed = now
            editable = False
    included = [r for r in rows if r["id"] not in report.excluded]
    stats = report.snapshot or statistics(included)
    if update:
        if report.reviewed:
            report.snapshot = stats
        report.save()
    meta = dict(id=report.pk, status=status(report), created=report.created, reviewed=report.reviewed,
                method=report.method, changed=stamp != report.fingerprint, **stats)
    if export:
        if not report.reviewed:
            raise ValidationError("Complete the review before downloading.")
        # Free-text issue locations may contain apartment numbers or names.
        meta["groups"] = {k:v for k,v in stats["groups"].items() if k != "Issue location"}
        return reply(**meta, methodology="Staff selection from authorized search results. "
                     "Manual additions may fall outside filters. Only included cases are counted. Raw locations omitted.",
                     candidates=len(report.candidates), excluded=len(report.excluded), added=len(report.added))
    return reply(**meta, reviewer=report.reviewer.get_full_name() or report.reviewer.username,
                 editable=editable, revision=report.revision, question=report.question,
                 filters=report.filters, notes=report.notes, added=report.added, excluded=report.excluded,
                 included=[r["id"] for r in included], rows=rows)


class Findings(APIView):
    def mine(self, request):
        return Finding.objects.filter(Q(creator=request.user) | Q(reviewer=request.user)).select_related("reviewer")

    @transaction.atomic
    def get(self, request, pk=None, export=False):
        refresh(request)
        if pk is None:
            reports = [dict(id=r.pk, status=status(r), question=r.question or r.filters.get("query", ""),
                            created=r.created) for r in self.mine(request).order_by("-pk")
                       if allowed(request.user, r.candidates + r.added)]
            staff = {p.pk: str(p) for p in m.StaffProfile.objects.select_related("user").filter(
                user__is_active=True).exclude(user=request.user) if role(p.user)}
            return reply(reports=reports, staff=staff)
        report = self.mine(request).filter(pk=pk).first()
        if not report:
            raise Http404
        return detail(request, report, timezone.now(), export)

    def post(self, request, pk=None, export=False):
        if export:
            raise Http404
        form = (Update if pk else Create)(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        if not pk:
            return Overview().search(request, data["filters"], data)
        with transaction.atomic():
            refresh(request)
            report = self.mine(request).select_for_update().filter(pk=pk).first()
            if not report:
                raise Http404
            return detail(request, report, timezone.now(), update=data)
