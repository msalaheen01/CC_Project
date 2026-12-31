from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import ValidationError

from api.access import visible_cases
from cases.models import CaseActivity
from .matching import QUOTE, conflicts, references
from .models import Association, Message, Thread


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


def log(thread, message):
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


@transaction.atomic
def deliver(request, staff, pk, *, client_id, inbound, body, cc, **envelope):
    duplicate = Message.objects.filter(client_id=client_id).select_related("thread").first()
    if duplicate:
        t = duplicate.thread
        if (t.mailbox_id == staff.pk and (pk == t.pk if pk is not None else all(
                getattr(t, k) == v for k, v in envelope.items()))
                and (duplicate.body, duplicate.cc, duplicate.inbound) == (body, cc, inbound)):
            return t
        raise ValidationError("Message key already used. Start a new draft.")
    excerpt = QUOTE.split(body, 1)[0].strip()
    if not excerpt:
        raise ValidationError("Include new text before quoted correspondence.")
    thread = lock_thread(staff, pk) if pk is not None else Thread.objects.create(mailbox=staff, **envelope)
    local, external = address(staff), thread.correspondent
    message = Message.objects.create(
        thread=thread, client_id=client_id, body=body, cc=cc, inbound=inbound,
        sender=external if inbound else local, recipient=local if inbound else external,
        unread=inbound, pending=bool(thread.case_id), excerpt=excerpt, references=references(excerpt),
    )
    if thread.case_id:
        case = visible_cases(request).select_for_update().filter(pk=thread.case_id).first()
        if case:
            thread.case = case
        if thread.paused or not case or conflicts(request, thread, message):
            thread.paused = message.pending = True
            message.save(update_fields=["pending"])
        else:
            log(thread, message)
    thread.revision += 1
    thread.save()
    return thread


@transaction.atomic
def confirm(request, staff, pk, *, case, revision, reason, exclude):
    thread = lock_thread(staff, pk)
    if thread.revision != revision:
        raise ValidationError("Conversation changed. Refresh before confirming.")
    allowed = visible_cases(request).select_for_update()
    previous = thread.case_id
    if previous:
        get_object_or_404(allowed, pk=previous)
        if not reason:
            raise ValidationError("Explain the correction or review.")
        if case == previous and not thread.paused:
            raise ValidationError("Already linked.")
    thread.case = get_object_or_404(allowed, pk=case)
    if not previous:
        # Earlier mail remains available as context, without timeline backfill.
        log(thread, thread.messages.last())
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
