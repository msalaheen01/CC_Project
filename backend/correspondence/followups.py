"""A reminder is a dated view of an agency dependency, never a second CARE task."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers as s
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from api.access import visible_cases
from api.serializers import Strict
from api.workflow import check_assignee
from cases import models as m, workflow
from cases.shifts import partition
from .models import Outreach, ResponseReview, Message

OFFICE = ZoneInfo("America/New_York")
SUGGEST = {"investigating": "Check investigation progress", "documents": "Obtain requested documents"}
KINDS = [*SUGGEST, "progress", "resolution", "acknowledgment", "uncertain"]


def business_due(sent):
    day = sent.astimezone(OFFICE).date()
    for _ in range(5):
        day += timedelta(days=1)
        while day.weekday() >= 5:
            day += timedelta(days=1)
    return day


def responsible(case):
    assignment = case.ownerships.filter(ended_at=None).select_related("staff__user").first()
    return assignment.staff if assignment else getattr(case.created_by, "staffprofile", None)


def schedule(person, due, now):
    if not person or not person.user.is_active:
        return None
    zone = ZoneInfo(person.timezone)
    valid, _ = partition(person.shifts.all())
    for shift in valid:
        start = max(now, shift.starts_at, datetime.combine(due, time.min, zone))
        if shift.available_minutes and shift.ends_at > start:
            return start.astimezone(zone).date()
    return None


def finish(window, when, actor, outcome, reason, evidence=None):
    window.ended_at, window.ended_by, window.outcome = when, actor, outcome
    window.reason, window.evidence = reason, evidence
    window.save()


def mark(message, dependency, evidence):
    activity = message.activity
    activity.dependency, activity.evidence = dependency, evidence
    activity.full_clean()
    activity.save(update_fields=["dependency", "evidence"])


def track(thread, message, existing=None):
    if not message.inquiry or message.inbound or hasattr(message, "outreach"):
        return
    if message.following_id:
        old = get_object_or_404(Outreach.objects.select_for_update(), pk=message.following_id,
                                dependency__case=thread.case, dependency__agency=thread.agency)
        if old.ended_at or old.message.sent_at >= message.sent_at:
            raise ValidationError("This inquiry has already changed. Refresh Follow-ups.")
        dep = old.dependency
        finish(old, message.sent_at, thread.mailbox, "followed", "Follow-up sent", message)
    elif existing:
        dep = get_object_or_404(thread.case.dependencies.select_for_update(), pk=existing,
                                agency=thread.agency, resolved_at=None, party="agency",
                                created_at__lte=message.sent_at)
        if dep.windows.exists():
            raise ValidationError("Use the existing follow-up.")
    else:
        # Staff confirmed both the case and the agency by logging an inquiry.
        thread.case.agency_links.get_or_create(
            agency=thread.agency, ended_at=None, defaults={"relationship_type": m.Relationship.SUPPORTING})
        dep = workflow.add_record(m.CaseDependency, case=thread.case, party="agency",
                                  agency=thread.agency, created_at=message.sent_at,
                                  description=thread.subject)
    mark(message, dep, "outreach")
    Outreach.objects.create(message=message, dependency=dep, due=business_due(message.sent_at))


class Command(Strict, s.Serializer):
    operation = s.ChoiceField(choices=["review", "approve", "dismiss", "resolve", "cancel", "send"])
    message = s.IntegerField(required=False, min_value=1)
    review = s.IntegerField(required=False, min_value=1)
    kind = s.ChoiceField(choices=KINDS, required=False)
    action = s.CharField(max_length=200, required=False)
    planned = s.DateField(required=False)
    body = s.CharField(max_length=20000, required=False)
    client_id = s.UUIDField(required=False)

    def validate(self, attrs):
        needed = {"review": ["message", "kind"], "approve": ["review", "action", "planned"],
                  "dismiss": ["review"], "resolve": ["review", "action"],
                  "cancel": ["action"], "send": ["body", "client_id"]}[attrs["operation"]]
        if set(attrs) != {"operation", *needed}:
            raise ValidationError("Check the required fields for this action.")
        return attrs


def incoming(window):
    # Keep unreviewed replies visible across repeat outreach and mailbox handoffs.
    return Message.objects.filter(
        thread__messages__outreach__dependency=window.dependency, inbound=True,
        activity__case=window.dependency.case, sent_at__gte=F("thread__messages__sent_at"),
    ).distinct()


def classify(window, actor, data):
    msg = get_object_or_404(Message.objects.select_for_update(), pk=data["message"],
                            pk__in=incoming(window))
    if msg.reviews.exclude(kind="uncertain").exists():
        raise ValidationError("Already reviewed.")
    kind = data["kind"]
    if kind not in ("uncertain", "acknowledgment"):
        mark(msg, window.dependency, "response")
    ResponseReview.objects.create(message=msg, window=window, reviewer=actor, kind=kind)


def decide(review, actor, data, now):
    if review.decision or review.kind not in SUGGEST:
        raise ValidationError("No pending suggestion.")
    review.decided_by, review.decided_at = actor, now
    review.decision = data["operation"]
    if review.decision == "approve":
        if review.kind == "investigating" and review.window.ended_at:
            raise ValidationError("This inquiry window ended. Dismiss the superseded suggestion.")
        review.action, review.planned = data["action"], data["planned"]
        if review.planned < now.astimezone(OFFICE).date():
            raise ValidationError("Choose today or later.")
        if review.kind == "documents":
            dep = review.window.dependency
            person = responsible(dep.case)
            if not person:
                raise ValidationError("Assign the case first.")
            check_assignee(dep.case, person)
            if dep.casetask_set.filter(task_type="document_request", status__in=m.ACTIVE_TASKS).exists():
                raise ValidationError("An active document task already exists. Review it in Tasks.")
            review.task = workflow.add_record(
                m.CaseTask, case=dep.case, dependency=dep, staff=person, task_type="document_request",
                title=review.action, instructions=review.message.excerpt, estimated_minutes=15,
                due_at=datetime.combine(review.planned, time.max, OFFICE))
    review.save()



def describe(window, user, now):
    dep, msg = window.dependency, window.message
    case, thread = dep.case, msg.thread
    person = responsible(case)
    resident = case.primary_constituent
    today = now.astimezone(OFFICE).date()
    end = window.ended_at.astimezone(OFFICE).date() if window.ended_at else today
    overdue = max(0, (end - window.due).days)
    state = window.outcome or ("overdue" if overdue else "today" if window.due == today else "upcoming")
    reviews = []
    for review in window.reviews.select_related("message", "reviewer__user", "decided_by__user", "task").order_by("pk"):
        reviews.append(dict(id=review.pk, kind=review.kind, text=review.message.excerpt,
                            reviewer=str(review.reviewer), at=review.reviewed_at,
                            decision=review.decision, by=str(review.decided_by or ""), decided=review.decided_at,
                            action=review.action, planned=review.planned, suggestion=SUGGEST.get(review.kind),
                            default_date=max(today, business_due(review.message.sent_at)),
                            task=review.task_id, task_status=review.task.status if review.task else None))
    pending = []
    if not window.ended_at:
        for letter in incoming(window).prefetch_related("reviews"):
            if not any(r.kind != "uncertain" for r in letter.reviews.all()):
                pending.append(dict(id=letter.pk, text=letter.excerpt, sent=letter.sent_at))
    return dict(id=window.pk, case=case.pk, number=case.case_number, issue=case.title,
                constituent=f"{resident.first_name} {resident.last_name}", agency=dep.agency.name,
                owner=str(person or "Unassigned"), due=window.due, overdue=overdue, state=state,
                workday=None if window.ended_at else schedule(person, window.due, now),
                thread=thread.pk if thread.mailbox.user_id == user.pk else None,
                subject=thread.subject, text=msg.excerpt, sent=msg.sent_at, sender=str(thread.mailbox),
                history=[dict(text=x.excerpt, sent=x.sent_at, inbound=x.inbound)
                         for x in thread.messages.filter(activity__case=case)],
                ended=window.ended_at, reason=window.reason, ended_by=str(window.ended_by or ""),
                evidence=window.evidence.excerpt if window.evidence else None,
                pending=pending, reviews=reviews)


class Followups(APIView):
    def get(self, request, pk=None):
        now = timezone.now()
        rows = Outreach.objects.filter(dependency__case__in=visible_cases(request)).select_related(
            "dependency__case__primary_constituent", "dependency__agency", "message__thread__mailbox__user",
            "ended_by__user", "evidence").order_by("due", "pk")
        if pk:
            rows = rows.filter(pk=pk)
        return Response([describe(w, request.user, now) for w in rows])

    @transaction.atomic
    def post(self, request, pk=None):
        from .services import deliver
        actor = workflow.require_staff(request.user)
        command = Command(data=request.data)
        command.is_valid(raise_exception=True)
        data = command.validated_data
        op = data["operation"]
        window = get_object_or_404(Outreach.objects.select_for_update(),
                                   pk=pk, dependency__case__in=visible_cases(request))
        dep = window.dependency
        get_object_or_404(visible_cases(request).select_for_update(), pk=dep.case_id)
        now = timezone.now()
        if op == "send" and window.attempts.filter(client_id=data["client_id"], body=data["body"],
                                                   thread__mailbox=actor).exists():
            return Response({"id": pk})
        if window.ended_at and op not in ("approve", "dismiss"):
            raise ValidationError("This response window is closed.")
        if op == "review":
            classify(window, actor, data)
        elif op == "send":
            thread = window.message.thread
            own = thread.mailbox_id == actor.pk
            if own and thread.paused:
                raise ValidationError("Review held mail first.")
            envelope = {} if own else dict(case=dep.case, agency=dep.agency, subject=thread.subject,
                                           correspondent=thread.correspondent)
            sent = deliver(request, actor, thread.pk if own else None, client_id=data["client_id"],
                           inbound=False, following=pk, body=data["body"], cc=[], **envelope)
            if sent.paused:
                raise ValidationError("Possible conflicting case details. Check the message before sending.")
        elif op in ("approve", "dismiss"):
            review = get_object_or_404(window.reviews, pk=data["review"])
            decide(review, actor, data, now)
        else:
            evidence = None
            if op == "resolve":
                evidence = get_object_or_404(window.reviews, pk=data["review"], kind="resolution").message
            workflow.resolve_dependency(dep, data["action"])
            finish(window, now, actor, "resolved" if evidence else "cancelled", data["action"], evidence)
        return Response({"id": pk})

