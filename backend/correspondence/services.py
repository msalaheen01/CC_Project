from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from api.access import visible_cases
from cases.models import CaseActivity
from .matching import QUOTE, conflicts, references
from .models import Association, Message, Thread
from .followups import track


def address(staff):
    return f"staff-{staff.pk}@office.example.test"


def lock_thread(staff, pk):
    return get_object_or_404(Thread.objects.select_for_update(), mailbox=staff, pk=pk)


def accessible(request, thread):
    if not thread.case_id:
        return True
    return visible_cases(request).filter(pk=thread.case_id).exists()


def owner(case):
    active = case.ownerships.filter(ended_at=None).first()
    return active.staff if active else None


def log(thread, message, existing=None):
    """Called inside the locked thread transaction only."""
    if message.activity_id:
        return
    activity = CaseActivity(
        case=thread.case, occurred_at=message.sent_at, summary=thread.subject,
        actor_user=None if message.inbound else thread.mailbox.user,
        activity_type="received_correspondence" if message.inbound else "sent_correspondence",
        direction="inbound" if message.inbound else "outbound", detail=message.excerpt,
    )
    activity.full_clean()
    activity.save()
    message.activity = activity
    message.pending = False
    message.responsible = owner(thread.case)
    message.save()
    track(thread, message, existing)


@transaction.atomic
def deliver(request, staff, pk, *, client_id, inbound, body, cc, inquiry=False,
            following=None, existing=None, **envelope):
    if inbound and (inquiry or following) or existing and (pk is None or not inquiry or following):
        raise ValidationError("Select a linked outbound inquiry.")
    if following:
        inquiry = True
    duplicate = Message.objects.filter(client_id=client_id).select_related("thread").first()
    if duplicate:
        t = duplicate.thread
        if (t.mailbox_id == staff.pk and (pk == t.pk if pk is not None else all(
                getattr(t, k) == v for k, v in envelope.items()))
                and (duplicate.body, duplicate.cc, duplicate.inbound, duplicate.inquiry,
                     duplicate.following_id) == (body, cc, inbound, inquiry, following)):
            return t
        raise ValidationError("Message key already used. Start a new draft.")
    excerpt = QUOTE.split(body, 1)[0].strip()
    if not excerpt:
        raise ValidationError("Include new text before quoted correspondence.")
    thread = lock_thread(staff, pk) if pk is not None else Thread.objects.create(mailbox=staff, **envelope)
    local, external = address(staff), thread.correspondent
    if following and pk and not thread.messages.filter(outreach__pk=following, outreach__ended_at=None).exists():
        raise ValidationError("Choose a request in this conversation.")
    if not inbound and thread.case_id and not accessible(request, thread):
        raise ValidationError("Case access required.")
    message = Message.objects.create(
        thread=thread, client_id=client_id, body=body, cc=cc, inbound=inbound,
        inquiry=inquiry, following_id=following,
        sender=external if inbound else local, recipient=local if inbound else external,
        unread=inbound, pending=bool(thread.case_id), excerpt=excerpt, references=references(excerpt),
    )
    if thread.case_id:
        case = visible_cases(request).select_for_update().filter(pk=thread.case_id).first()
        if case:
            thread.case = case
        if thread.paused or not case or conflicts(request, thread, message):
            if existing:
                raise ValidationError("Review the conflict before linking to an existing dependency.")
            thread.paused = message.pending = True
            message.save(update_fields=["pending"])
        else:
            log(thread, message, existing)
    thread.revision += 1
    thread.save()
    return thread


def correct_inquiry(thread, target):
    """Only move an untouched dependency created by this exact outreach."""
    messages = thread.messages.all()
    if not messages.filter(outreach__isnull=False).exists():
        return
    error = ValidationError("Cannot move shared or reviewed outreach. Both cases need prior agency links.")
    if thread.paused or messages.count() != 1 or target.status == "closed":
        raise error
    msg = messages.get()
    window = msg.outreach
    dep = thread.case.dependencies.select_for_update().get(pk=window.dependency_id)
    if (dep.created_at != msg.sent_at or dep.resolved_at or window.ended_at or
            window.reviews.exists() or dep.windows.count() != 1 or dep.casetask_set.exists() or
            msg.activity.dependency_id != dep.pk or dep.caseactivity_set.exclude(pk=msg.activity_id).exists()):
        raise error
    for case in (thread.case, target):
        if not case.agency_links.filter(agency=thread.agency, ended_at=None, added_at__lte=msg.sent_at).exists():
            raise error
    dep.case = target
    dep.save(update_fields=["case"])


@transaction.atomic
def confirm(request, staff, pk, *, case, revision, reason, exclude, existing=None):
    thread = lock_thread(staff, pk)
    if thread.revision != revision:
        raise ValidationError("Conversation changed. Refresh before confirming.")
    allowed = visible_cases(request).select_for_update()
    previous = thread.case_id
    if previous:
        thread.case = get_object_or_404(allowed, pk=previous)
        if not reason:
            raise ValidationError("Explain the correction or review.")
        if case == previous and not thread.paused:
            raise ValidationError("Already linked.")
    target = get_object_or_404(allowed, pk=case)
    if previous and previous != case:
        correct_inquiry(thread, target)
    thread.case = target
    if not previous:
        # Preserve latest-only logging for general mail. Marked inquiries are explicit evidence.
        latest = thread.messages.last()
        for inquiry in thread.messages.filter(inquiry=True).exclude(pk=latest.pk):
            log(thread, inquiry)
        log(thread, latest, existing)
    else:
        for message in thread.messages.all():
            if message.activity_id and previous != case:
                message.activity.case = thread.case
                message.activity.save(update_fields=["case"])
                message.responsible = owner(thread.case)
                message.save(update_fields=["responsible"])
            elif message.pending and not exclude:
                log(thread, message)
    excluded = list(thread.messages.filter(pending=True).values_list("pk", flat=True))
    thread.messages.filter(pending=True).update(pending=False)
    Association.objects.create(
        thread=thread, actor=staff, previous_id=previous, target=thread.case,
        reason=reason, excluded_ids=excluded,
        message_ids=list(thread.messages.exclude(activity=None).values_list("pk", flat=True)),
    )
    thread.paused = False
    thread.revision += 1
    thread.save()
    return thread
