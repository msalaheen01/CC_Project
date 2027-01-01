"""Permission-scoped community signals. No persistent group inventory or case actions."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from django.conf import settings
from django.core import signing
from django.db import transaction
from django.db.models import OuterRef, Prefetch, Q, Subquery, Value
from django.db.models.functions import Coalesce
from django.http import Http404
from django.utils import timezone
from rest_framework import serializers as s
from rest_framework.exceptions import ValidationError
from rest_framework.views import APIView

from care.clocks import calculate
from care.models import SchedulingPolicy
from cases import models as m
from .access import visible_cases
from .analytics import digest, refresh, reply, unresolved
from .intelligence import tokens, ZONE
from .models import CommunityMark
from .serializers import Strict


class Selection(Strict, s.Serializer):
    view = s.ChoiceField(choices=["brief"], default="brief")
    analysis = s.CharField(required=False)
    month = s.RegexField(r"^20\d\d-(0[1-9]|1[0-2])$", required=False)
    group = s.CharField(max_length=64, required=False)
    action = s.ChoiceField(choices=["inspect", "new", "acknowledged", "investigating", "dismissed",
                                    "exclude", "restore"], default="inspect")
    case = s.IntegerField(min_value=1, required=False)

    def validate(self, attrs):
        if bool(attrs.get("analysis")) != bool(attrs.get("group")):
            raise ValidationError("Run the analysis before opening a group.")
        if attrs["action"] != "inspect" and not attrs.get("group"):
            raise ValidationError("Select a current group.")
        if (attrs["action"] in ("exclude", "restore")) != ("case" in attrs):
            raise ValidationError("Select one current case for a membership change.")
        return attrs


def period(options, now):
    local = now.astimezone(ZONE)
    first = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    previous = (first-timedelta(days=1)).replace(day=1)
    start = datetime.strptime(options["month"], "%Y-%m").replace(tzinfo=ZONE) if "month" in options else previous
    if start > first:
        raise ValidationError("Choose the current month or an earlier month.")
    end = (start+timedelta(days=32)).replace(day=1)-timedelta(microseconds=1)
    return (start-timedelta(days=1)).replace(day=1), start, min(now, end)


def documents(scope):
    return list(scope.order_by("pk").values_list("pk", "title", "description"))


def vectors_for(docs):
    from .semantic import local_index
    index = local_index()
    with index.lock:
        index.sync(docs)
        return {pk: entry[1][0] for pk, entry in index.entries.items()}


def records(scope, end):
    """Replay status and active dependencies at cutoff without writing to case history."""
    policy = SchedulingPolicy.objects.filter(created_at__lte=end).last() or SchedulingPolicy()
    qs = scope.select_related("category").prefetch_related(
        Prefetch("status_events", queryset=m.CaseStatusEvent.objects.filter(changed_at__lte=end)
                 .only("case_id", "changed_at", "from_status", "to_status", "outcome")),
        Prefetch("reviews", queryset=m.CaseReview.objects.only("case_id", "reviewed_at")),
        Prefetch("activities", queryset=m.CaseActivity.objects.filter(occurred_at__lte=end).only(
            "case_id", "occurred_at", "activity_type", "direction", "contact_result", "evidence", "dependency_id")),
        Prefetch("dependencies", queryset=m.CaseDependency.objects.filter(
            Q(resolved_at=None) | Q(resolved_at__gt=end), party="agency", created_at__lte=end)
            .select_related("agency")),
        Prefetch("agency_links", queryset=m.CaseAgency.objects.filter(
            Q(ended_at=None) | Q(ended_at__gt=end), added_at__lte=end).select_related("agency")))
    rows = {}
    for case in qs.order_by("opened_at", "pk"):
        event = max(case.status_events.all(), key=lambda e: (e.changed_at, e.pk), default=None)
        status = event.to_status if event else case.status
        outcome = event.outcome if event and status == "closed" else ""
        if not unresolved(dict(status=status, outcome=outcome)):
            continue
        agencies = {link.agency.name for link in case.agency_links.all()}
        for dep in case.dependencies.all():
            # Filter above includes dependencies resolved only after this historical cutoff.
            dep.resolved_at = None
            agencies.add(dep.agency.name)
        clocks = calculate(case, policy, end)
        overdue = sum(a["followup"]["due"] < end for a in clocks["agencies"])
        unanswered = any(a["followup"]["source"] and a["response"]["due"] < end and
                         (not a["response"]["source"] or a["response"]["source"] < a["followup"]["source"])
                         for a in clocks["agencies"])
        contexts = [("Development", case.development), ("Issue location", case.issue_location),
                    ("Management", case.management)] + [("Agency", name) for name in sorted(agencies)]
        rows[case.pk] = dict(id=case.pk, number=case.case_number, title=case.title, category=case.category.name,
                             location=case.issue_location.strip(), status=status, outcome=outcome,
                             opened=timezone.localdate(case.opened_at, ZONE), safety=case.safety_concern,
                             overdue=overdue, unanswered=unanswered,
                             review=status != "closed" and clocks["review"]["ratio"] >= 1,
                             contexts=[(k, v.strip()) for k,v in contexts if v.strip()],
                             content=digest((case.title, case.description)),
                             duplicate=digest((tokens(case.title+" "+case.description),
                                               case.issue_location.strip().casefold(),
                                               timezone.localdate(case.opened_at, ZONE))))
    return rows


def clusters(rows, vectors):
    """First-fit complete-link within each recorded anchor. Never join via a bridge."""
    limit = settings.COMMUNITY_SIMILARITY
    buckets = defaultdict(list)
    for pk, row in rows.items():
        for kind, name in row["contexts"]:
            buckets[kind, name.casefold()].append(pk)
        # A category alone can only qualify via a substantial frequency increase.
        buckets["Category", row["category"]].append(pk)
    for (kind, key), ids in buckets.items():
        if len(ids) < 2:
            continue
        parts = []
        for pk in ids:
            for members in parts:
                if vectors is None:
                    related = rows[pk]["category"] == rows[members[0]]["category"]
                else:
                    related = all(float(vectors[pk] @ vectors[other]) >= limit for other in members)
                if related:
                    members.append(pk)
                    break
            else:
                parts.append([pk])
        for members in parts:
            if len(members) >= 2:
                yield kind, key, members


def preceding(start):
    return (start-timedelta(days=1)).replace(day=1)


def signals(items, start, category_only):
    # Repeated same-day copies stay inspectable but cannot independently trigger alerts.
    distinct = list({r["duplicate"]:r for r in reversed(items)}.values())
    current = sum(r["opened"] >= start for r in distinct)
    earlier = len(distinct)-current
    previous = preceding(start)
    prior = sum(previous <= r["opened"] < start for r in distinct)
    flags = []
    if current >= settings.COMMUNITY_SURGE_MIN and current-prior >= settings.COMMUNITY_SURGE_DELTA:
        flags.append("increase")
    if category_only and not flags:
        # Weak context needs a qualifying surge, even for carried-over issues.
        history = Counter(r["opened"].replace(day=1) for r in distinct if r["opened"] < start)
        if not any(n >= settings.COMMUNITY_SURGE_MIN and
                   n-history[preceding(month)] >= settings.COMMUNITY_SURGE_DELTA
                   for month, n in history.items()):
            return []
    if not category_only and len(distinct) >= settings.COMMUNITY_CONCENTRATION:
        flags.append("concentration")
    if len({r["duplicate"] for r in items if r["overdue"] or r["unanswered"]}) >= 2:
        flags.append("agency")
    if len({r["duplicate"] for r in items if r["safety"]}) >= 2:
        flags.append("safety")
    if flags or category_only:
        if earlier >= 2:
            flags.append("persistent")
        if earlier < settings.COMMUNITY_CONCENTRATION <= len(distinct) and earlier < 2:
            flags.append("new")
    return flags


def candidates(rows, vectors, start):
    found = []
    for kind, key, ids in clusters(rows, vectors):
        items = [rows[i] for i in ids]
        if signals(items, start, kind == "Category"):
            found.append((kind, key, ids))
    # Prefer explicit contexts and broader coherent groups. One case supports one finding.
    used = set()
    for kind, key, ids in sorted(found, key=lambda g: (g[0]=="Category", -len(g[2]))):
        remaining = [i for i in ids if i not in used]
        if signals([rows[i] for i in remaining], start, kind == "Category"):
            used.update(remaining)
            yield kind, key, remaining


def describe(kind, key, rows, ids, start, mark, inspect):
    kept = [rows[i] for i in ids if i not in mark.excluded]
    flags = signals(kept, start, kind == "Category")
    first = kept[0] if kept else rows[ids[0]]
    context = key if kind == "Category" else next(v for k,v in first["contexts"] if k == kind and v.casefold()==key)
    recent = sum(r["opened"] >= start for r in kept)
    previous = preceding(start)
    prior = sum(previous <= r["opened"] < start for r in kept)
    older = len(kept)-recent-prior
    safety = sum(r["safety"] for r in kept)
    overdue = sum(r["overdue"] for r in kept)
    unanswered = sum(r["unanswered"] for r in kept)
    unique = len({r["duplicate"] for r in kept})
    recent_unique = len({r["duplicate"] for r in kept if r["opened"] >= start})
    prior_unique = len({r["duplicate"] for r in kept if previous <= r["opened"] < start})
    reasons = {
        "concentration": f"{unique} similar reports share this recorded context after checking for copies.",
        "increase": f"After checking for copies, openings rose from {prior_unique} to {recent_unique}.",
        "agency": "Multiple cases have overdue follow-ups or outreach without a recorded reply past the response deadline.",
        "safety": f"{safety} cases record health or safety concerns. Verify the reports.",
        "persistent": f"{prior+older} cases opened before the selected month remain unresolved.",
        "new": "The concentration threshold was reached this period.",
    }
    group = dict(key=mark.signature, state=mark.state, topic=first["title"], kind=kind, context=context,
                 total=len(kept), unresolved=sum(unresolved(r) for r in kept),
                 locations=len({r["location"].casefold() for r in kept if r["location"]}),
                 overdue=overdue, unanswered=unanswered, reviews=sum(r["review"] for r in kept),
                 safety=safety, recent=recent, prior=prior, older=older, duplicates=len(kept)-unique,
                 flags=flags, reasons=[reasons[f] for f in flags],
                 coordinate=bool(flags and ({"safety","increase","agency"} & set(flags)
                                 or kind in ("Development","Management") and len(kept)>=3)))
    if inspect:
        group["cases"] = [dict(id=i, excluded=i in mark.excluded, **{k: rows[i][k] for k in
                          ("number","title","status","opened","location","category","safety","overdue","review")})
                          for i in ids]
    return group


class Community(APIView):
    def post(self, request):
        form = Selection(data=request.data)
        form.is_valid(raise_exception=True)
        options = form.validated_data
        # Reuse the signed group membership on inspection. No persistent report or
        # inference on a detail request. Current authorization remains authoritative.
        signer = signing.Signer(salt="community.monthly.v1")
        selected = options.get("group")
        analysis = options.get("analysis")
        if selected:
            try:
                user, month, at, semantic, plan, fingerprint = signer.unsign_object(analysis)
            except signing.BadSignature:
                raise Http404
            if user != request.user.pk or options.get("month", month) != month:
                raise Http404
            options["month"] = month
            now = datetime.fromisoformat(at)
        else:
            now = timezone.now()
        prior, start, end = period(options, now)

        def scope():
            # Include older unresolved cases, without encoding the entire resolved archive.
            event = m.CaseStatusEvent.objects.filter(case_id=OuterRef("pk"), changed_at__lte=end
                                                   ).order_by("-changed_at", "-pk")
            return visible_cases(request).filter(opened_at__lte=end).alias(
                last_outcome=Coalesce(Subquery(event.values("outcome")[:1]), Value(""))
            ).exclude(last_outcome__in=["resolved", "withdrawn", "referred"])

        if not selected:
            original = documents(scope())
            try:
                vectors = vectors_for(original) if original else {}
            except Exception:
                vectors = None
            semantic = vectors is not None
        with transaction.atomic():
            refresh(request)
            current = scope()
            if not selected and documents(current) != original:
                raise ValidationError("Visible records changed. Analyze Community Issues again.")
            rows = records(current, end)
            if selected:
                if digest(rows) != fingerprint:
                    raise Http404
            else:
                plan = list(candidates(rows, vectors, start.date()))
                analysis = signer.sign_object([request.user.pk, start.strftime("%Y-%m"), now.isoformat(),
                                               semantic, plan, digest(rows)])
            groups = []
            for kind, key, ids in plan:
                signature = digest([kind, key, [rows[i] for i in ids], semantic])
                inspecting = signature == selected
                mark = CommunityMark.objects.filter(user=request.user, signature=signature).first()
                if not mark:
                    mark = CommunityMark(user=request.user, signature=signature)
                action = options["action"] if inspecting else "inspect"
                if action != "inspect":
                    if action in ("exclude","restore"):
                        pk = options["case"]
                        if pk not in ids:
                            raise Http404
                        excluded = set(mark.excluded)
                        (excluded.add if action=="exclude" else excluded.discard)(pk)
                        mark.excluded = sorted(excluded)
                    else:
                        mark.state = action
                    mark.save()
                groups.append(describe(kind,key,rows,ids,start.date(),mark,inspecting))
            if selected and not any("cases" in group for group in groups):
                raise Http404
            return reply(groups=groups, at=now, prior=prior.date(), start=start.date(),
                         end=end.astimezone(ZONE).date(), current=now.astimezone(ZONE).strftime("%Y-%m"),
                         analysis=analysis, semantic=semantic, threshold=settings.COMMUNITY_SIMILARITY)
