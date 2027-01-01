"""Case-scoped thank-you letters. No writes to case or communication records."""
import re
from copy import deepcopy
from datetime import date
from io import BytesIO
from zoneinfo import ZoneInfo

from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .access import visible_cases
from .models import Letter

REPORT_ZONE = ZoneInfo("America/New_York")
MODULES = ["Agency outreach", "Management coordination", "Staff follow-ups",
           "Referrals and appointments", "Assistance provided", "Additional details"]
OUTCOMES = {
    "Constituent confirmed": "Thank you for confirming that the issue has been resolved.",
    "Agency reported": "The agency reported that the issue has been resolved.",
    "Assistance only": "We provided assistance but have not received confirmation of a resolution.",
    "Referral or information": "We provided referral information. The outcome remains unconfirmed.",
    "Other": "",
}


def name(user):
    return user.get_full_name() or user.username


def initial(case):
    p = case.primary_constituent
    recipient = f"{p.first_name} {p.last_name}"
    today = timezone.localdate(timezone=REPORT_ZONE)
    addr = p.addresses.filter(valid_from__lte=today).filter(
        Q(valid_until=None) | Q(valid_until__gte=today)).order_by("-is_primary", "-valid_from").first()
    address = "\n".join(filter(None, [addr.address_line_1, addr.address_line_2,
                                     f"{addr.city}, {addr.state} {addr.postal_code}"])) if addr else ""
    return dict(office="Willow Bay Community Office", date=today.isoformat(), recipient=recipient,
                address=address, salutation=f"Dear {recipient},", issue="",
                opening="It was our pleasure to assist you with", body="",
                modules=[dict(title=t, enabled=False, text="") for t in MODULES],
                outcome="", wording="", confirmed=False, closing="Sincerely,",
                signature="Constituent Services Team\nWillow Bay Community Office")


def require(condition, message="Check the letter fields."):
    if not condition:
        raise ValidationError(message)


def valid_text(s):
    return isinstance(s, str) and len(s) <= 16000 and not re.search(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", s)


def validate(c, case):
    require(isinstance(c, dict) and c.keys() == initial(case).keys())
    for key in c.keys() - {"modules", "confirmed"}:
        require(valid_text(c[key]))
    require(type(c["confirmed"]) is bool and c["outcome"] in ["", *OUTCOMES])
    try:
        require(date.fromisoformat(c["date"]).isoformat() == c["date"], "Choose a valid letter date.")
    except ValueError:
        raise ValidationError("Choose a valid letter date.")
    require(isinstance(c["modules"], list) and len(c["modules"]) == len(MODULES))
    titles = set()
    for m in c["modules"]:
        require(isinstance(m, dict) and set(m) == {"title", "text", "enabled"}
                and m["title"] in MODULES and valid_text(m["text"]) and type(m["enabled"]) is bool)
        titles.add(m["title"])
    require(len(titles) == len(MODULES))


def compose(c):
    parts = []
    if c["issue"].strip():
        parts.append((c["opening"].strip() + " " + c["issue"].strip()).strip().rstrip(".") + ".")
    for m in c["modules"]:
        if m["enabled"]:
            parts.append(m["text"].strip())
    return "\n\n".join(filter(None, parts))


def ready(c):
    require(all(c[k].strip() for k in ("office", "recipient", "salutation", "issue", "body",
                                      "outcome", "wording", "closing", "signature"))
            and c["confirmed"], "Complete the letter and confirm the outcome wording.")


def record(letter, user, action, comment=""):
    letter.serial += 1
    letter.save()
    letter.events.create(actor=user, action=action, comment=comment, version=letter.version,
                         snapshot=deepcopy(letter.content))


def change(letter, user, manager, data):
    action = data.get("action")
    require(type(data.get("serial")) is int and data["serial"] == letter.serial,
            "This letter changed. Reload before continuing.")
    comment = data.get("comment", "")
    require(valid_text(comment))
    state = letter.state
    if action == "Correct":
        require(state == "Finalized")
        letter.version += 1
        letter.state, letter.review = "Draft", "Optional"
        letter.content["confirmed"] = False
        letter.content["date"] = timezone.localdate(timezone=REPORT_ZONE).isoformat()
    elif action == "Save":
        require(state in ("Draft", "Changes requested", "Approved"), "Return to draft before editing.")
        c = data.get("content")
        validate(c, letter.case)
        if state == "Approved" and c != letter.content:
            letter.state, letter.review = "Changes requested", "Superseded"
        letter.content = c
    elif action == "Submit":
        require(state in ("Draft", "Changes requested"))
        ready(letter.content)
        letter.state, letter.review = "In review", "Pending"
    elif action in ("Approve", "Request changes"):
        require(state == "In review")
        if not manager or user == letter.author or user == letter.events.filter(action="Submit").last().actor:
            raise PermissionDenied("An independent supervisor must review this letter.")
        require(action == "Approve" or comment.strip(), "Explain the requested changes.")
        letter.state = letter.review = "Approved" if action == "Approve" else "Changes requested"
    elif action == "Withdraw":
        require(state in ("In review", "Changes requested", "Approved"))
        letter.state, letter.review = "Draft", "Withdrawn"
    elif action == "Finalize":
        require(state in ("Draft", "Approved") and letter.case.status == "closed",
                "Close the case and complete or withdraw any review first.")
        ready(letter.content)
        letter.first_final = letter.first_final or timezone.now()
        letter.state = "Finalized"
    else:
        raise ValidationError("Unknown letter action.")
    record(letter, user, action, comment)


def document(c, final, version):
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = Inches(1)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Times New Roman", Pt(12)
    normal.paragraph_format.line_spacing = 1.1
    normal.paragraph_format.space_after = Pt(9)
    normal.paragraph_format.widow_control = True
    header = section.header.paragraphs[0]
    header.style = normal
    tag = header.add_run(f"FICTIONAL DEMONSTRATION     /     {'FINALIZED' if final else 'DRAFT'}     /     VERSION {version}")
    tag.font.size, tag.bold = Pt(9), True
    tag.font.color.rgb = RGBColor.from_string("40596B")
    title = doc.add_paragraph()
    title.paragraph_format.space_after = Pt(18)
    title.add_run(c["office"]).bold = True
    title.runs[0].font.size = Pt(18)
    doc.add_paragraph(date.fromisoformat(c["date"]).strftime("%B %d, %Y"))
    doc.add_paragraph("\n".join(filter(None, [c["recipient"], c["address"]])))
    doc.add_paragraph(c["salutation"]).paragraph_format.keep_with_next = True
    for paragraph in c["body"].split("\n\n"):
        doc.add_paragraph(paragraph)
    doc.add_paragraph(c["wording"]).paragraph_format.keep_with_next = True
    doc.add_paragraph(c["closing"]).paragraph_format.keep_with_next = True
    doc.add_paragraph(c["signature"]).paragraph_format.keep_together = True
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def summary(l):
    p = l.case.primary_constituent
    return dict(id=l.pk, case=l.case_id, number=l.case.case_number, category=l.case.category.name,
                constituent=f"{p.first_name} {p.last_name}", staff=name(l.author), state=l.state,
                review=l.review, version=l.version, created=l.created, modified=l.modified,
                finalized=l.first_final, serial=l.serial)


def detail(l, request):
    from .letter_writing import provider

    history = [dict(action=e.action, by=name(e.actor), at=e.at, comment=e.comment, version=e.version)
               for e in l.events.select_related("actor").order_by("-pk")]
    submitter = l.events.filter(action="Submit").order_by("-pk").values_list("actor_id", flat=True).first()
    return {**summary(l), "writing": provider(), "content": l.content, "history": history,
            "can_review": request.role != "liaison" and request.user.pk not in (l.author_id, submitter)}


def scoped(request):
    return Letter.objects.filter(case__in=visible_cases(request)).select_related(
        "author", "case__primary_constituent", "case__category")


class Letters(APIView):
    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "private, no-store"
        return response

    def get(self, request, case=None, pk=None, version=None):
        qs = scoped(request)
        if pk:
            l = get_object_or_404(qs, pk=pk)
            if version is None:
                return Response(detail(l, request))
            c = get_object_or_404(l.events, action="Finalize", version=version).snapshot if version else l.content
            response = HttpResponse(document(c, bool(version) or l.state == "Finalized", version or l.version),
                                    content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            response["Content-Disposition"] = f'attachment; filename="TKL-{pk}-v{version or l.version}.docx"'
            response["X-Content-Type-Options"] = "nosniff"
            return response
        if case:
            obj = get_object_or_404(visible_cases(request), pk=case)
            return Response(dict(rows=[summary(l) for l in qs.filter(case=obj).order_by("-modified")],
                                 outcomes=OUTCOMES))
        return self.log(request, qs)

    def log(self, request, qs):
        params = request.query_params
        try:
            month = date.fromisoformat(params.get("month", timezone.localdate(timezone=REPORT_ZONE).isoformat()[:7]) + "-01")
        except ValueError:
            raise ValidationError("Choose a month.")
        rows = [summary(l) for l in qs.order_by("created" if params.get("sort") == "old" else "-created")]
        options = {key: sorted({row[key] for row in rows}) for key in ("staff", "category", "state")}
        rows = [r for r in rows if all(not params.get(k) or params[k] == r[k] for k in options)
                and params.get("q", "").casefold() in " ".join(
                    r[k] for k in ("constituent", "number", "category", "staff")).casefold()]

        def matches(dt):
            return dt and timezone.localdate(dt, REPORT_ZONE).replace(day=1) == month

        created = [r for r in rows if matches(r["created"])]
        finalized = [r for r in rows if matches(r["finalized"])]
        ytd = [r for r in rows if r["finalized"] and
               month.replace(month=1) <= timezone.localdate(r["finalized"], REPORT_ZONE).replace(day=1) <= month]
        counts = {"Drafts created": len(created), "First finalized": len(finalized),
                  "Awaiting review": sum(r["state"] == "In review" for r in created),
                  "Outstanding drafts": sum(r["state"] in ("Draft", "Changes requested", "Approved")
                                            for r in created), "Finalized YTD": len(ytd),
                  "Outstanding (all dates)": sum(r["state"] != "Finalized" for r in rows)}
        if params.get("all") == "outstanding":
            rows = [r for r in rows if r["state"] != "Finalized"]
        elif params.get("all") != "1":
            rows = [r for r in rows if matches(r["created"]) or matches(r["finalized"])]
        return Response(dict(options=options, counts=counts, rows=rows))

    @transaction.atomic
    def post(self, request, case=None, pk=None, version=None):
        require(isinstance(request.data, dict) and version is None)
        if case:
            obj = get_object_or_404(visible_cases(request).select_for_update(), pk=case)
            l = Letter(case=obj, author=request.user, content=initial(obj))
            record(l, request.user, "Create")
        else:
            require(pk)
            l = get_object_or_404(scoped(request).select_for_update(), pk=pk)
            if request.data.get("action") == "Compose":
                c = request.data.get("content")
                validate(c, l.case)
                return Response({"body": compose(c)})
            change(l, request.user, request.role != "liaison", request.data)
        return Response(detail(l, request))
