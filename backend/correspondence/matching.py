"""Deterministic evidence, restricted to the caller's case directory."""
import re

from django.db.models import Prefetch
from cases.models import CaseActivity
from api.access import visible_cases
from .models import Thread

REFERENCE = re.compile(
    r"\b(311|ref(?:erence)?|ticket|complaint|sr)\b"
    r"(?:\s+(?:complaint|request|number|no\.?|ref(?:erence)?|id|sr|service))*"
    r"[\s:#-]+([a-z0-9]+(?:-[a-z0-9]+)*)", re.I)
QUOTE = re.compile(r"^\s*(?:>|On .+ wrote:\s*$|-+\s*Original Message\s*-+|From: .+@)", re.I | re.M)


def references(text):
    return sorted({("311:" if tag == "311" else "ref:") + value.upper()
                   for tag, value in REFERENCE.findall(text) if re.search(r"\d", value)})


def normalize(text):
    return " " + " ".join(re.findall(r"\w+", text.casefold())) + " "


def directory(request):
    return visible_cases(request).select_related("primary_constituent").prefetch_related(
        "primary_constituent__addresses", "agency_links", Prefetch("activities", queryset=CaseActivity.objects.select_related("message")))


def identity(case):
    person = case.primary_constituent
    return dict(id=case.pk, title=f"{case.case_number} · {case.title} · {person.first_name} {person.last_name}")


def history(thread, case):
    return Thread.objects.filter(mailbox=thread.mailbox, agency=thread.agency,
                                 case=case, paused=False).exclude(pk=thread.pk)


def confirmed_refs(thread):
    # Include pre-confirmation context, but never learn from rejected or held mail.
    excluded = {pk for change in thread.changes.all() for pk in change.excluded_ids}
    refs = set(references(thread.subject))
    for message in thread.messages.all():
        if not message.pending and message.pk not in excluded:
            refs.update(message.references)
    return refs


def known(case, prior):
    refs = set(references(case.title + "\n" + case.description))
    for a in case.activities.all():
        if not hasattr(a, "message"):
            refs.update(references(a.summary + "\n" + a.detail))
    for other in prior:
        refs.update(confirmed_refs(other))
    return refs


def signals(case, text):
    p = case.primary_constituent
    names = [f"{name} {p.last_name}" for name in (p.first_name, p.preferred_name) if name]
    places = [case.issue_location, *(a.address_line_1 for a in p.addresses.all())]
    return {value for value in names + places if value and normalize(value).strip()
            and normalize(value) in text}


def suggestions(request, thread):
    messages = list(thread.messages.all())
    text = normalize("\n".join([thread.subject, *(m.excerpt for m in messages)]))
    refs = set(references(thread.subject)).union(*(m.references for m in messages))
    rows = []
    for case in directory(request):
        prior = list(history(thread, case))
        matched = refs & known(case, prior)
        reasons = [f"Reference {r}" for r in sorted(matched)]
        clues = sorted(signals(case, text))
        reasons.extend(clues)
        score = 10 * len(matched) + 4 * len(clues)
        if normalize(case.title) in text:
            reasons.append("Case title")
            score += 3
        if any(t.correspondent == thread.correspondent for t in prior):
            reasons.append("Previously linked agency sender")
            score += 2
        if any(a.agency_id == thread.agency_id and not a.ended_at for a in case.agency_links.all()):
            reasons.append("Case agency")
            score += 1
        rows.append(dict(**identity(case), reasons=reasons, score=score))
    return sorted(rows, key=lambda r: (-r["score"], r["id"]))


def conflicts(request, thread, message):
    current = thread.case
    expected = known(current, history(thread, current))
    local = confirmed_refs(thread)
    expected.update(local)
    incoming = set(message.references)
    for ref in incoming:
        if ref not in local and any(r.split(":")[0] == ref.split(":")[0] for r in local):
            return True
    for ref in incoming - expected:
        prefix = ref.split(":")[0] + ":"
        if any(r.startswith(prefix) for r in expected) or sum(r.startswith(prefix) for r in incoming) > 1:
            return True
    text = normalize(message.excerpt)
    shared = signals(current, text)
    for other in directory(request).exclude(pk=current.pk):
        if signals(other, text) - shared:
            return True
        if incoming - expected and (incoming - expected) & known(other, history(thread, other)):
            return True
    return False
