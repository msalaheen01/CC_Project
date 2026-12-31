from django.shortcuts import get_object_or_404
from rest_framework import serializers as s
from rest_framework.exceptions import MethodNotAllowed
from rest_framework.response import Response
from rest_framework.views import APIView

from api.serializers import Strict
from api.access import visible_cases
from cases.models import Agency, StaffProfile
from .matching import identity, suggestions, references
from .models import Thread
from .services import accessible, address, confirm, deliver


def fictional(value):
    if not value.lower().endswith(".test"):
        raise s.ValidationError("Use a fictional address ending in .test.")


class Draft(Strict, s.Serializer):
    inquiry = s.BooleanField(default=False)
    following = s.IntegerField(min_value=1, required=False)
    existing = s.IntegerField(min_value=1, required=False)
    client_id = s.UUIDField()
    inbound = s.BooleanField()
    body = s.CharField(max_length=20000, trim_whitespace=False)
    cc = s.ListField(child=s.EmailField(validators=[fictional]), max_length=20, default=list)


class Compose(Draft):
    agency = s.PrimaryKeyRelatedField(queryset=Agency.objects.filter(is_active=True))
    subject = s.CharField(max_length=200)
    correspondent = s.EmailField(validators=[fictional])


class Link(Strict, s.Serializer):
    existing = s.IntegerField(min_value=1, required=False)
    case = s.IntegerField(min_value=1)
    revision = s.IntegerField()
    reason = s.CharField(max_length=1000, allow_blank=True, default="")
    exclude = s.BooleanField(default=False)


class Read(Strict, s.Serializer):
    unread = s.BooleanField()


def mailbox(request):
    return get_object_or_404(StaffProfile, user=request.user)


def describe(request, t, detail=False):
    available = accessible(request, t)
    if not available:
        return dict(id=t.pk, subject="Restricted conversation", state="restricted",
                    linked=None, agency="", correspondent="", messages=[], references=[])
    messages = list(t.messages.all())
    result = dict(
        id=t.pk, subject=t.subject, agency=t.agency.name, correspondent=t.correspondent,
        revision=t.revision, linked=identity(t.case) if t.case_id and available else None,
        state="restricted" if not available else "review" if t.paused else
              "linked" if t.case_id else "unmatched",
        references=references(t.subject),
        messages=[dict(id=m.pk, sender=m.sender, recipient=m.recipient, cc=m.cc,
                       inbound=m.inbound, inquiry=m.inquiry, unread=m.unread, body=m.body, sent_at=m.sent_at,
                       references=m.references, logged=available and bool(m.activity_id),
                       pending=available and m.pending) for m in messages],
    )
    if detail and available:
        result["windows"] = [dict(id=m.outreach.pk, label=m.excerpt[:80]) for m in messages
                             if hasattr(m, "outreach") and not m.outreach.ended_at]
        result["dependencies"] = list(visible_cases(request).filter(
            dependencies__agency=t.agency, dependencies__resolved_at=None,
            dependencies__windows=None).values("id", "dependencies__id", "dependencies__description"))
        result["choices"] = suggestions(request, t)
        allowed = {row["id"] for row in result["choices"]}
        result["changes"] = [
            dict(at=c.changed_at, reason=c.reason, previous=c.previous_id, target=c.target_id,
                 excluded=c.excluded_ids)
            for c in t.changes.order_by("-pk")
            if c.target_id in allowed and (not c.previous_id or c.previous_id in allowed)
        ]
    return result


class Mail(APIView):
    def get(self, request, pk=None, action=None):
        if action:
            raise MethodNotAllowed('GET')
        staff = mailbox(request)
        rows = Thread.objects.filter(mailbox=staff).select_related(
            "agency", "case__primary_constituent").prefetch_related("messages")
        if pk is not None:
            return Response(describe(request, get_object_or_404(rows, pk=pk), True))
        return Response(dict(address=address(staff), threads=[describe(request, t) for t in rows]))

    def post(self, request, pk=None, action=None):
        staff = mailbox(request)
        if pk is not None and not action:
            raise MethodNotAllowed("POST")
        schema = {"read": Read, "link": Link, "reply": Draft, None: Compose}[action]
        data = schema(data=request.data)
        data.is_valid(raise_exception=True)
        if action == "read":
            thread = get_object_or_404(Thread, mailbox=staff, pk=pk)
            if not accessible(request, thread):
                raise s.ValidationError("Case access required.")
            thread.messages.filter(inbound=True).update(**data.validated_data)
        elif action == "link":
            thread = confirm(request, staff, pk, **data.validated_data)
        else:
            thread = deliver(request, staff, pk, **data.validated_data)
        return Response({"id": thread.pk})
