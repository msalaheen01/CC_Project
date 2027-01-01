"""Permission-scoped lexical retrieval with live CARE summaries."""
import re
import unicodedata
from difflib import SequenceMatcher
from math import ceil
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Prefetch, prefetch_related_objects
from django.utils import timezone
from rest_framework import serializers as s
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from care.clocks import calculate
from care.models import SchedulingPolicy
from cases import models as m
from .access import role, visible_cases
from .serializers import Strict

ZONE = ZoneInfo("America/New_York")
PAGE = 15
IGNORE = set("a an and are at about case cases find for from how in involving is me of on or please "
             "show the to with issue issues problem problems".split())
VARIANTS = {"heating": "heat", "heated": "heat", "heaters": "heater", "lifts": "elevator",
            "lift": "elevator", "wheelchairs": "wheelchair", "accessible": "accessibility",
            "st": "street", "ave": "avenue", "rd": "road", "blvd": "boulevard", "ln": "lane"}


def tokens(text):
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return re.findall(r"[^\W_]+", "".join(c for c in normalized if not unicodedata.combining(c)))


def canonical(word):
    if word in VARIANTS:
        return VARIANTS[word]
    if len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us")):
        return word[:-1]
    return word


def terms(query):
    words = tokens(query)
    return list(dict.fromkeys([w for w in words if w not in IGNORE] or words))


def contains(value, needle, aliases=None):
    mapping = aliases or {}
    hay = [mapping.get(w, w) for w in tokens(value)]
    wanted = [mapping.get(w, w) for w in tokens(needle)]
    return bool(wanted) and any(hay[i:i+len(wanted)] == wanted for i in range(len(hay)))


def similarity(term, word):
    if term == word:
        return 1
    if canonical(term) == canonical(word):
        return .9
    if (min(len(term), len(word)) >= 5 and abs(len(term)-len(word)) <= 1
            and term.isalpha() and word.isalpha()
            and SequenceMatcher(None, term, word, autojunk=False).ratio() >= .84):
        return .65
    return 0


def lexical(query, title, description):
    """Score each term once, preferring title hits. No global corpus statistics."""
    if not query:
        return 1, []
    best = {}
    for field, text in (("Title", title), ("Description", description)):
        words = tokens(text)
        candidates = dict.fromkeys(words)
        for a, b in zip(words, words[1:]):
            if a + b in query and a+b not in candidates:
                candidates[a+b] = a + " " + b
        # Also match spaced queries against a single compound in the record.
        for a, b in zip(query, query[1:]):
            if a+b in candidates:
                for part in (a, b):
                    best.setdefault(part, (.9, f"{field}: {part} via {a+b}"))
        for term in query:
            for word, original in candidates.items():
                quality = similarity(term, word)
                if not quality:
                    continue
                weight = quality * (1.4 if field == "Title" else 1)
                if weight > best.get(term, (0,))[0]:
                    found = original or word
                    reason = found if term == found else f"{term} → {found}"
                    best[term] = weight, f"{field}: {reason}"
    score = len(best) * 10 + sum(v[0] for v in best.values())
    return score, [v[1] for v in best.values()]


MIN_SIMILARITY = .25


def rank_documents(documents, query, mode, scores=None, threshold=MIN_SIMILARITY):
    """Input order breaks ties. Fuse only the already scoped candidate lists."""
    words = terms(query)
    reasons = {pk: [] for pk, _, _ in documents}
    lexical_scores = {}
    if mode != "semantic":
        for pk, title, description in documents:
            score, reasons[pk] = lexical(words, title, description)
            if score:
                lexical_scores[pk] = score
    semantic_scores = {}
    if mode != "keyword":
        for pk, _, _ in documents:
            score = scores[pk]
            if score >= threshold:
                semantic_scores[pk] = score
                reasons[pk].append(f"Title / description similarity: {score:.2f}")
    if mode == "hybrid":
        ranking = {}
        for method in (lexical_scores, semantic_scores):
            for rank, pk in enumerate(sorted(method, key=method.get, reverse=True), 1):
                ranking[pk] = ranking.get(pk, 0) + 1 / (60 + rank)
    else:
        ranking = lexical_scores if mode == "keyword" else semantic_scores
    hits = [pk for pk in reasons if pk in ranking]
    return [(pk, reasons[pk]) for pk in sorted(hits, key=ranking.get, reverse=True)]


def totals(rows):
    return {
        "total": len(rows),
        "unresolved": sum(r["status"] != "closed" or r["outcome"] in (
            "unresolved", "partially_resolved") for r in rows),
        "closed": sum(r["status"] == "closed" for r in rows),
        "resolved": sum(r["status"] == "closed" and r["outcome"] == "resolved" for r in rows),
        "agency": sum(r["agency_due"] for r in rows),
        "review": sum(r["review_due"] for r in rows),
    }


class Filters(Strict, s.Serializer):
    mode = s.ChoiceField(choices=("keyword", "semantic", "hybrid"), default="keyword")
    query = s.CharField(max_length=160, allow_blank=True, default="")
    name = s.CharField(max_length=200, allow_blank=True, default="")
    number = s.CharField(max_length=32, allow_blank=True, default="")
    address = s.CharField(max_length=200, allow_blank=True, default="")
    category = s.IntegerField(min_value=1, required=False)
    staff = s.IntegerField(min_value=0, required=False)
    status = s.ChoiceField(choices=m.Status.choices, required=False)
    start = s.DateField(required=False)
    end = s.DateField(required=False)
    page = s.IntegerField(min_value=1, max_value=1000000, default=1)

    def validate(self, attrs):
        if attrs.get("start") and attrs.get("end") and attrs["start"] > attrs["end"]:
            raise s.ValidationError("Start date must not be after end date.")
        if attrs["query"] and not tokens(attrs["query"]):
            raise s.ValidationError("Enter a word or case filter.")
        return attrs


def matches(case, owner, filters, today):
    person = case.primary_constituent
    if filters["number"] and filters["number"].casefold() != case.case_number.casefold():
        return False
    if filters["name"] and not any(contains(f"{first} {person.last_name}", filters["name"])
                                   for first in (person.first_name, person.preferred_name)):
        return False
    if filters.get("status", case.status) != case.status:
        return False
    if filters.get("category", case.category_id) != case.category_id:
        return False
    if "staff" in filters and filters["staff"] != (owner.staff_id if owner else 0):
        return False
    opened = timezone.localdate(case.opened_at, ZONE)
    if not filters.get("start", opened) <= opened <= filters.get("end", opened):
        return False
    if filters["address"]:
        addresses = [case.issue_location] + [
            " ".join((a.address_line_1, a.address_line_2, a.city, a.state, a.postal_code))
            for a in person.addresses.all()
            if a.valid_from <= today and (not a.valid_until or a.valid_until >= today)]
        if not any(contains(addr, filters["address"], VARIANTS) for addr in addresses):
            return False
    return True


def summarize(case, policy, now):
    clocks = calculate(case, policy, now)
    outcome = ""
    if case.status == "closed":
        event = max((e for e in case.status_events.all() if e.to_status == "closed"),
                    key=lambda e: (e.changed_at, e.pk), default=None)
        outcome = event.outcome if event else ""
    return dict(id=case.pk, number=case.case_number, title=case.title,
                description=case.description[:270] + ("…" if len(case.description) > 270 else ""),
                category=case.category.name, status=case.status, outcome=outcome,
                opened=timezone.localdate(case.opened_at, ZONE),
                closed=timezone.localdate(case.closed_at, ZONE) if case.closed_at else None,
                agency_due=any(a["followup"]["due"] < now for a in clocks["agencies"]),
                review_due=case.status != "closed" and clocks["review"]["ratio"] >= 1)


class Intelligence(APIView):
    def candidates(self, request, f, today):
        scope = visible_cases(request).select_related("category", "primary_constituent").prefetch_related(
            "primary_constituent__addresses", Prefetch("ownerships", queryset=m.CaseOwnership.objects.filter(
                ended_at=None).select_related("staff__user"), to_attr="current"))
        cases, staff, categories = {}, {}, {}
        for case in scope.order_by("-opened_at", "-pk"):
            owner = case.current[0] if case.current else None
            if owner:
                staff[owner.staff_id] = str(owner.staff)
            categories[case.category_id] = case.category.name
            if not matches(case, owner, f, today):
                continue
            cases[case.pk] = case
        documents = [(c.pk, c.title, c.description) for c in cases.values()]
        return cases, staff, categories, documents

    def post(self, request):
        form = Filters(data=request.data)
        form.is_valid(raise_exception=True)
        f = form.validated_data
        now = timezone.now()
        today = timezone.localdate(now, ZONE)
        mode = f["mode"] if f["query"] else "keyword"
        original = scores = None
        warning = ""
        if mode != "keyword":
            # Never hold the SQLite write reservation while loading or running MiniLM.
            original = self.candidates(request, f, today)[-1]
            try:
                from .semantic import local_index
                scores = local_index().scores(original, f["query"])
            except Exception:
                # Optional native libraries can fail at import, load or inference.
                # Do not leak model paths or input text through error messages.
                mode = "keyword"
                warning = "Local similarity search unavailable. Showing keyword results."
        return self.results(request, f, now, today, mode, original, scores, warning)

    @transaction.atomic
    def results(self, request, f, now, today, mode, original, scores, warning):
        if original is not None:
            user = get_user_model().objects.filter(pk=request.user.pk, is_active=True).first()
            if not user or not (current_role := role(user)):
                raise PermissionDenied()
            request.role = current_role
        cases, staff, categories, documents = self.candidates(request, f, today)
        if original is not None and documents != original:
            mode = "keyword"
            warning = "Cases changed during search. Showing current keyword results. Search again to refresh."
        ranked = rank_documents(documents, f["query"], mode, scores)
        # Only authorized hits need CARE inputs. Do not load note bodies.
        prefetch_related_objects(
            [cases[pk] for pk, _ in ranked],
            Prefetch("status_events", queryset=m.CaseStatusEvent.objects.only(
                "case_id", "changed_at", "from_status", "to_status", "outcome")),
            Prefetch("reviews", queryset=m.CaseReview.objects.only("case_id", "reviewed_at")),
            Prefetch("activities", queryset=m.CaseActivity.objects.only(
                "case_id", "occurred_at", "activity_type", "direction", "contact_result",
                "evidence", "dependency_id")), "dependencies")
        policy = SchedulingPolicy.objects.last()
        rows = [dict(**summarize(cases[pk], policy, now), reasons=reasons) for pk, reasons in ranked]
        pages = max(1, ceil(len(rows)/PAGE))
        page = min(f["page"], pages)
        return Response(dict(mode=mode, warning=warning, counts=totals(rows), rows=rows[(page-1)*PAGE:page*PAGE],
                             page=page, pages=pages, staff=staff, categories=categories, at=now),
                        headers={"Cache-Control": "private, no-store"})
