"""Simulated office conversations. No discussion or acknowledgment writes case activity."""
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers as s
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from cases import models as m, workflow
from cases.services import assign_owner
from cases.shifts import partition
from correspondence.models import Message, Outreach
from .access import role, visible_cases
from .models import Channel, Conversion, Post
from .serializers import Assignment, Strict
from .workflow import check_assignee


def posts(request, person):
    if not person:
        return Post.objects.none()
    return Post.objects.filter(
        Q(channel__isnull=False) | Q(author=person) | Q(recipient=person)
    ).filter(Q(case=None) | Q(case__in=visible_cases(request)))


def member(pk):
    person = get_object_or_404(m.StaffProfile, pk=pk, user__is_active=True)
    if not role(person.user):
        raise ValidationError("Select an active office member.")
    return person


class Compose(Strict, s.Serializer):
    body = s.CharField(max_length=4000)
    channel = s.IntegerField(min_value=1, required=False)
    recipient = s.IntegerField(min_value=1, required=False)
    parent = s.IntegerField(min_value=1, required=False)
    case = s.IntegerField(min_value=1, required=False)
    mentions = s.ListField(child=s.IntegerField(min_value=1), default=list, max_length=20)

    def validate(self, data):
        if sum(key in data for key in ("channel", "recipient", "parent")) != 1:
            raise ValidationError("Choose a channel, colleague or thread.")
        if "parent" in data and "case" in data:
            raise ValidationError("Replies inherit the original case.")
        return data


class Link(Strict, s.Serializer):
    case = s.IntegerField(min_value=1)
    confirm = s.ChoiceField(choices=[True])


class Configure(Strict, s.Serializer):
    name = s.CharField(max_length=70)


class Action(Strict, s.Serializer):
    confirm = s.ChoiceField(choices=[True])
    kind = s.ChoiceField(choices=["assignment", "handoff", "cover", "task", "update",
                                  "cm_referral", "cm_monitoring"])
    staff = s.IntegerField(min_value=1)
    instruction = s.CharField(max_length=200)
    deadline = s.DateTimeField(required=False)
    obligations = s.CharField(max_length=2000, required=False)
    correspondence = s.CharField(max_length=2000, required=False)
    deadlines = s.CharField(max_length=2000, required=False)

    def validate(self, data):
        kind = data["kind"]
        if kind in ("handoff", "cover") and not all(
                k in data for k in ("obligations", "correspondence", "deadlines")):
            raise ValidationError("Include obligations, correspondence and pending deadlines.")
        if kind in ("task", "update", "cover") and not data.get("deadline"):
            raise ValidationError("A due or return time is required.")
        if data.get("deadline") and data["deadline"] <= timezone.now() and kind in ("task", "update", "cover"):
            raise ValidationError("Choose a future date and time.")
        return data


class Confirm(Strict, s.Serializer):
    confirm = s.ChoiceField(choices=[True])


def send(request, person, data):
    values = dict(author=person, body=data["body"])
    if "parent" in data:
        parent = get_object_or_404(posts(request, person).select_for_update(), pk=data["parent"], parent=None)
        values.update(parent=parent, channel=parent.channel, case=parent.case)
        if parent.recipient_id:
            values["recipient"] = parent.author if parent.author_id != person.pk else parent.recipient
    else:
        if "channel" in data:
            values["channel"] = get_object_or_404(Channel, pk=data["channel"])
        else:
            values["recipient"] = member(data["recipient"])
            if values["recipient"] == person:
                raise ValidationError("Select another staff member.")
        if "case" in data:
            case = get_object_or_404(visible_cases(request).select_for_update(), pk=data["case"])
            values.update(case=case, linked_by=person, linked_at=timezone.now())
    mentions = [member(pk) for pk in set(data["mentions"])]
    if values.get("recipient") and any(p != values["recipient"] for p in mentions):
        raise ValidationError("Only mention the direct recipient.")
    post = Post.objects.create(**values)
    post.mentions.set(mentions)
    post.readers.add(person)
    return post


def transfer(request, case, target, reason):
    schema = Assignment(data={"staff": target.pk, "reason": reason}, context={"request": request})
    schema.is_valid(raise_exception=True)
    return assign_owner(case, assigned_by=request.user, **schema.validated_data)


def convert(request, person, post, data):
    if not post.case_id:
        raise ValidationError("Link the conversation to a case first.")
    case = get_object_or_404(visible_cases(request).select_for_update(), pk=post.case_id)
    kind = data["kind"]
    if post.actions.filter(kind=kind).exists():
        raise ValidationError("Already converted. Open the existing record.")
    target = member(data.pop("staff"))
    if post.recipient_id and target.pk not in (post.author_id, post.recipient_id):
        raise ValidationError("Choose a participant or use a case-linked channel.")
    data.pop("confirm")
    item = Conversion(post=post, actor=person, staff=target, **data)
    current = case.ownerships.filter(ended_at=None).first()
    if kind in ("assignment", "handoff", "cover"):
        if post.actions.filter(ownership__isnull=False).exists():
            raise ValidationError("This message already transferred ownership.")
        if current and current.staff_id == target.pk:
            raise ValidationError("Choose a different owner.")
        if kind == "cover" and not current:
            raise ValidationError("Assign a permanent owner first.")
        item.previous = current.staff if current else None
        item.ownership = transfer(request, case, target, item.instruction)
    else:
        check_assignee(case, target)
        if kind in ("task", "update"):
            if request.role == "liaison" and target != person:
                raise PermissionDenied()
            item.task = workflow.add_record(
                m.CaseTask, case=case, staff=target, title=item.instruction,
                instructions="Internal update requested" if kind == "update" else "Internal request",
                task_type="other", estimated_minutes=15, due_at=item.deadline)
        else:
            if case.flags.filter(flag_type=kind, removed_at=None).exists():
                raise ValidationError("This flag is already active.")
            item.flag = workflow.add_record(m.CaseFlag, case=case, flag_type=kind,
                                            applied_by=person, reason=item.instruction)
    item.save()
    # A previously read request needs attention again after an operational change.
    if target != person:
        post.readers.remove(target)
    return item


def describe_action(item):
    if item.task_id:
        status = item.task.status
    elif item.flag_id:
        status = "removed" if item.flag.removed_at else "active"
    elif item.ownership.ended_at:
        status = "returned" if item.handback_id else "transferred"
    else:
        status = "acknowledged" if item.ownership.acknowledged_at else "awaiting acknowledgment"
    return dict(id=item.pk, kind=item.kind, staff=item.staff_id, actor=item.actor_id,
                at=item.created_at, instruction=item.instruction, deadline=item.deadline,
                status=status, task=item.task_id, flag=item.flag_id, ownership=item.ownership_id,
                previous=item.previous_id, obligations=item.obligations, correspondence=item.correspondence,
                deadlines=item.deadlines, current_staff=item.task.staff_id if item.task_id else item.staff_id)


def conversation(request, person):
    rows = posts(request, person).select_related("case").prefetch_related(
        "mentions", "readers", "actions__ownership", "actions__flag", "actions__task")
    case = request.query_params.get("case")
    if case:
        rows = rows.filter(case_id=s.IntegerField(min_value=1).run_validation(case))
    return [dict(id=p.pk, author=p.author_id, sent=p.sent_at, body=p.body, parent=p.parent_id,
                 channel=p.channel_id, recipient=p.recipient_id, case=p.case_id,
                 title=str(p.case) if p.case_id else "", mentions=[x.pk for x in p.mentions.all()],
                 unread=person not in p.readers.all(), actions=[describe_action(a) for a in p.actions.all()])
            for p in rows]


def available_shift(person, now):
    valid, _ = partition(person.shifts.all())
    return next((s for s in valid if s.available_minutes and s.ends_at > now), None)


def notices(request, person, now):
    manager = request.role != "liaison"
    scope = Q(staff=person) if person else Q(pk__in=[])
    if manager:
        scope |= Q(ended_at=None) | Q(acknowledged_at=None)
    rows = m.CaseOwnership.objects.filter(scope).select_related(
        "case", "assigned_by", "staff__user", "conversion").prefetch_related("staff__shifts").order_by("-started_at")
    allowed = set(visible_cases(request).values_list("pk", flat=True))
    result = []
    for row in rows:
        own = row.staff == person
        permitted = row.case_id in allowed
        action = getattr(row, "conversion", None)
        shift = available_shift(row.staff, now)
        urgent = permitted and row.case.priority == "high" and not row.ended_at
        if not own and not (urgent or action or not row.acknowledged_at):
            continue
        result.append(dict(
            id=row.pk, own=own, staff=str(row.staff), at=row.started_at,
            by=row.assigned_by.get_full_name() or row.assigned_by.get_username(),
            acknowledged=row.acknowledged_at, ended=row.ended_at, urgent=urgent,
            case=row.case_id if permitted else None, title=str(row.case) if permitted else "Transferred case",
            reason=row.reason if permitted else "", off_hours=row.off_hours, expected=row.expected_shift,
            next_shift=shift.starts_at if shift else None, working=bool(shift and shift.starts_at <= now),
            return_due=action.deadline if action and action.kind == "cover" and permitted else None,
            handoff=action.obligations if permitted and action else "",
            correspondence=action.correspondence if permitted and action else "",
            deadlines=action.deadlines if permitted and action else ""))
    return result



def handoff(case):
    tasks = case.tasks.filter(status__in=m.ACTIVE_TASKS).order_by("due_at")
    windows = Outreach.objects.filter(dependency__case=case, ended_at=None).order_by("due")
    work = [task.title for task in tasks] + [w.dependency.description for w in windows]
    dates = [f"{t.title} · {t.due_at.isoformat()}" for t in tasks]
    dates += [f"{t.title} · hard deadline {t.hard_deadline.isoformat()}" for t in tasks if t.hard_deadline]
    dates += [f"{w.dependency.description} · {w.due}" for w in windows]
    recent = Message.objects.filter(activity__case=case).order_by("-sent_at")[:3]
    return dict(obligations="\n".join(work), deadlines="\n".join(dates),
                correspondence="\n".join(f"{x.sent_at.date()} · {x.excerpt[:300]}" for x in recent))


class Messages(APIView):
    def get(self, request, op=None, pk=None):
        person = getattr(request.user, "staffprofile", None)
        if op == "handoff":
            return Response(handoff(get_object_or_404(visible_cases(request), pk=pk)))
        if op == "summary":
            if not person:
                return Response({"pending": 0})
            now = timezone.now()
            shift = available_shift(person, now)
            waiting = person.ownerships.filter(acknowledged_at=None, ended_at=None)
            return Response(dict(pending=waiting.count(), outside=waiting.filter(off_hours=True).count(),
                                 working=bool(shift and shift.starts_at <= now)))
        if op == "count":
            unread = posts(request, person).exclude(readers=person).count() if person else 0
            pending = person.ownerships.filter(acknowledged_at=None).count() if person else 0
            return Response(dict(unread=unread, pending=pending))
        if "case" in request.query_params:
            return Response(conversation(request, person))
        return Response(dict(channels=list(Channel.objects.values("id", "name")),
                             posts=conversation(request, person),
                             notices=notices(request, person, timezone.now()),
                             cases=[dict(id=c.pk, name=str(c)) for c in visible_cases(request).order_by("-pk")]))

    @transaction.atomic
    def post(self, request, op=None, pk=None):
        person = getattr(request.user, "staffprofile", None)
        if op == "channel":
            if request.role == "liaison":
                raise PermissionDenied()
            schema = Configure(data=request.data)
            schema.is_valid(raise_exception=True)
            name = schema.validated_data["name"]
            if Channel.objects.filter(name__iexact=name).exclude(pk=pk).exists():
                raise ValidationError("Channel name in use.")
            channel = get_object_or_404(Channel, pk=pk) if pk else Channel()
            channel.name = name
            channel.save()
            return Response({"id": channel.pk})
        if not person and not (op == "return" and request.role != "liaison"):
            raise PermissionDenied("A staff profile is required.")
        schemas = {None: Compose, "link": Link, "convert": Action, "return": Confirm,
                   "ack": Confirm, "read": StrictEmpty}
        if op not in schemas:
            raise ValidationError("Unknown operation.")
        schema = schemas[op](data=request.data)
        schema.is_valid(raise_exception=True)
        data = schema.validated_data
        if op is None:
            return Response({"id": send(request, person, data).pk}, status=201)
        if op == "ack":
            assignment = get_object_or_404(m.CaseOwnership.objects.select_for_update(), pk=pk, staff=person)
            if not assignment.acknowledged_at:
                assignment.acknowledged_at = timezone.now()
                assignment.save(update_fields=["acknowledged_at"])
            return Response({"at": assignment.acknowledged_at})
        if op == "return":
            item = get_object_or_404(Conversion.objects.select_for_update(), ownership_id=pk,
                                     kind="cover", ownership__case__in=visible_cases(request))
            case = get_object_or_404(visible_cases(request).select_for_update(), pk=item.ownership.case_id)
            if not case.ownerships.filter(pk=pk, ended_at=None).exists():
                raise ValidationError("This cover has already ended.")
            item.handback = transfer(request, case, member(item.previous_id), "Return after temporary coverage")
            item.save(update_fields=["handback"])
            return Response({"id": item.handback_id})
        post = get_object_or_404(posts(request, person).select_for_update(), pk=pk)
        if op == "read":
            post.readers.add(person)
        elif op == "link":
            if post.parent_id or post.case_id:
                raise ValidationError("Link the unlinked original conversation.")
            if post.author_id != person.pk and request.role == "liaison":
                raise PermissionDenied()
            case = get_object_or_404(visible_cases(request).select_for_update(), pk=data["case"])
            Post.objects.filter(Q(pk=pk) | Q(parent_id=pk)).update(
                case=case, linked_by=person, linked_at=timezone.now())
        else:
            convert(request, person, post, data)
        return Response({"id": pk})


class StrictEmpty(Strict, s.Serializer):
    pass

