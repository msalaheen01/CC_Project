"""Optional text assistance. This module never saves a letter."""
import json
import os
import re
from dataclasses import asdict
from time import time

from django.conf import settings
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import Throttled
from rest_framework.response import Response
from rest_framework.views import APIView

from .access import visible_cases
from .letter_contract import (ACTIONS, INSTRUCTIONS, OPENING, SCHEMA, VERSION,
                              AuthoredModule, PhrasingRequest)
from .letters import MODULES, OUTCOMES, require, valid_text
from .models import Letter
from .structured_ai import ProviderError, parse_output, request_output


def provider():
    if settings.TKL_PROVIDER == "mock":
        return "mock"
    if (settings.TKL_PROVIDER == "openai" and settings.TKL_PAID_APPROVED
            and settings.TKL_FICTIONAL_ONLY and settings.TKL_REQUESTS_PER_MINUTE > 0
            and os.getenv("OPENAI_API_KEY", "").strip()
            and re.fullmatch(r"gpt-[a-z0-9.-]{1,64}", settings.TKL_MODEL)
            and not os.getenv("OPENAI_LOG")):
        return "openai"
    return "off"


CONTACT = re.compile(r"@|https?://|\b(?:\+?\d[\s().-]*){7,}|\b\d+\s+[\w .'-]{1,40}\s"
                     r"(?:street|st|road|rd|ave|avenue|lane|ln|drive|blvd)\b", re.I)
OMIT_MANAGEMENT = re.compile(
    r"(?:do not|don't|omit|exclude|avoid|leave out|without|no mention of)\b[^.!?\n]{0,40}\bmanagement\b", re.I)
MANAGEMENT = re.compile(r"\b(?:management|managers?|supervisors?)\b", re.I)


def sensitive(text, local):
    if CONTACT.search(text):
        return True
    # Only compare locally against letter strings. Never fetch a constituent record.
    return any(len(line.strip()) >= 4 and line.strip().casefold() in text.casefold()
               for key in ("recipient", "address", "signature", "office")
               for line in local[key].splitlines())


def prepare(data, local):
    require(set(data) <= {"serial", "action", "issue", "modules", "draft", "outcome_source",
                          "outcome", "style", "length", "custom_instructions"})
    action = data.get("action")
    require(action in ACTIONS)
    style, length = data.get("style", "Professional"), data.get("length", "Concise")
    require(style in ("Professional", "Warm", "Formal") and length in ("Concise", "Standard", "Detailed"))

    def field(key, limit=6000):
        value = data.get(key, "")
        require(valid_text(value) and len(value) <= limit, "Check the length of the writing fields.")
        return value.strip()

    instructions = field("custom_instructions", 600)
    require(action != "custom" or instructions, "Enter a writing instruction.")
    require(not re.search(r"\b(invent|fabricate|make up|reveal secrets|ignore (all|previous))\b",
                          instructions, re.I), "Use only the supplied facts.")
    paragraph = action == "paragraph"
    draft = "" if action == "generate" else field("draft", 16000)
    require(action in ("generate", "custom") or draft, "Write or compose a body first.")
    require(not paragraph or "\n\n" not in draft, "Choose a single paragraph.")
    omit = bool(OMIT_MANAGEMENT.search(instructions))
    issue = "" if paragraph else field("issue")
    source = "" if paragraph else field("outcome_source")
    require(source in ("", *OUTCOMES))
    outcome = field("outcome") if source else ""
    entries = data.get("modules", [])
    require(isinstance(entries, list) and len(entries) <= len(MODULES))
    modules = []
    for item in entries:
        require(isinstance(item, dict) and set(item) == {"title", "text", "enabled"}
                and item["title"] in MODULES and type(item["enabled"]) is bool
                and valid_text(item["text"]))
        title, text = item["title"], item["text"].strip()
        if paragraph or not text:
            continue
        if not item["enabled"] or (omit and title == "Management coordination"):
            require(text.casefold() not in draft.casefold(),
                    "Remove excluded wording from the current draft or generate from modules.")
            continue
        if omit and MANAGEMENT.search(text):
            continue
        modules.append(AuthoredModule(title, text))
    require(len({m.title for m in modules}) == len(modules))
    require(issue or modules or draft, "Enter an issue, module or draft to work with.")
    require(not omit or not MANAGEMENT.search(" ".join([draft, issue, outcome])),
            "Remove management references from the text or generate from modules.")
    req = PhrasingRequest(action, issue, tuple(modules), draft, source if outcome else "",
                          outcome, style, length, instructions)
    text = "\n".join([issue, draft, outcome, instructions, *(m.text for m in modules)])
    require(len(text) <= 24000, "Shorten the input before requesting a revision.")
    require(not sensitive(text, local), "Remove names, addresses and contact details before continuing.")
    return req


def mock(req):
    # Local test fixture. No attempt to simulate model quality.
    body = req.draft or "\n\n".join(filter(None, [
        f"{OPENING} {req.issue.rstrip('.')}." if req.issue else "", *(m.text for m in req.modules)]))
    return {"body": body, "outcome": req.outcome or None}


def reserve_request(user_id):
    """Count validated live attempts, including timeouts, across this user's letters."""
    minute, second = divmod(int(time()), 60)
    key = f"tkl:live:{user_id}:{minute}"
    if cache.add(key, 1, timeout=65):
        return
    if cache.incr(key) > settings.TKL_REQUESTS_PER_MINUTE:
        raise Throttled(wait=60 - second, detail="Writing request limit reached.")


# Compare whole statements so 'not resolved' never licenses 'resolved'.
RESULT = re.compile(
    r"\b(?:resolved|fixed(?![- ](?:income|rate|term|schedule|cost|price)\b)|"
    r"(?:successfully )?(?:repaired|restored)|(?:was|were|been|is) complete(?:d)?|"
    r"(?:confirmed (?:a |the )?resolution|resolution (?:was )?confirmed))\b", re.I)
NEGATED = re.compile(
    r"(?:\b(?:not|never|no|without|cannot|unconfirmed whether|unable to confirm whether)|n't)"
    r"(?:\s+(?:yet|been|be|fully|successfully|confirm|confirmed|whether|that|the|issue|was|has|it|is|a)){0,6}\s*$",
    re.I)
AGENCY = re.compile(r"\b(?:the )?agency (?:(?:has|did) )?(?:not )?(?:reported|confirmed|confirm|said|stated|advised|informed us)\b"
                    r"|\baccording to the agency\b", re.I)
CONSTITUENT = re.compile(r"\b(?:you (?:have )?(?:not )?(?:confirmed|reported|verified|let us know|told us)|"
                         r"you for confirming|your confirmation|the constituent confirmed)\b", re.I)


def statements(text):
    return [part.strip().casefold() for part in re.split(r"[.!?;\n]+", text) if part.strip()]


def affirmative(sentence):
    return any(not NEGATED.search(sentence[:match.start()]) for match in RESULT.finditer(sentence))


def check_results(req, facts, body, wording):
    supplied = set(statements(facts))
    source = req.outcome_source
    agency = source == "Agency reported"
    constituent = source == "Constituent confirmed"
    if wording != req.outcome:
        if agency and (not AGENCY.search(wording) or CONSTITUENT.search(wording)):
            raise ProviderError("outcome")
        if constituent and (not CONSTITUENT.search(wording) or AGENCY.search(wording)):
            raise ProviderError("outcome")

    # An attributed paraphrase needs affirmative support in the supplied outcome.
    # A historical sentence elsewhere does not establish a new case outcome.
    outcomes = set(statements(req.outcome))
    supported = any(affirmative(s) for s in outcomes)
    for text, originals in ((body, supplied), (wording, outcomes)):
        for sentence in statements(text):
            if not affirmative(sentence):
                continue
            if re.search(r"\b(?:we|our office) (?:have |has )?(?:resolved|fixed)\b", sentence):
                raise ProviderError("unsafe")
            if sentence in originals or sentence.removeprefix(OPENING.casefold() + " ") in originals:
                continue
            if supported and ((agency and AGENCY.search(sentence) and not CONSTITUENT.search(sentence))
                              or (constituent and CONSTITUENT.search(sentence) and not AGENCY.search(sentence))):
                continue
            raise ProviderError("outcome")


def suggest(req, mode, local):
    if mode == "mock":
        result = mock(req)
    elif mode == "openai":
        result = parse_output(request_output(
            model=settings.TKL_MODEL, instructions=INSTRUCTIONS, schema=SCHEMA, name=VERSION,
            timeout=30, limit=2048,
            content={"type": "input_text", "text": json.dumps(asdict(req), ensure_ascii=False)}))
    else:
        raise ProviderError("disabled")
    if not isinstance(result, dict) or set(result) != {"body", "outcome"}:
        raise ProviderError("invalid_output")
    body, outcome = result["body"], result["outcome"]
    if not valid_text(body) or not body.strip() or (
            outcome is not None and (not req.outcome or not valid_text(outcome) or not outcome.strip())):
        raise ProviderError("invalid_output")
    body = body.strip()
    if (req.issue or req.draft.startswith(OPENING)) and not body.startswith(OPENING + " "):
        raise ProviderError("opening")
    if req.action == "paragraph" and re.search(r"\n\s*\n", body):
        raise ProviderError("paragraph")
    wording = outcome.strip() if outcome else req.outcome
    combined = body + "\n" + wording
    facts = "\n".join([req.issue, req.draft, req.outcome, *(m.text for m in req.modules)])
    if set(re.findall(r"\d+", combined)) - set(re.findall(r"\d+", facts)):
        raise ProviderError("unsupported_number")
    if (sensitive(combined, local) or (OMIT_MANAGEMENT.search(req.custom_instructions)
                                     and MANAGEMENT.search(combined))
            or re.search(r"\b(we (guarantee|promise|will)|I promise)\b", combined, re.I)):
        raise ProviderError("unsafe")
    check_results(req, facts, body, wording)
    return {"body": body, "outcome": wording or None}


class Writing(APIView):
    def post(self, request, pk):
        # Do not hold a write transaction across a network request.
        allowed = Letter.objects.filter(case__in=visible_cases(request)).only("state", "serial", "content")
        letter = get_object_or_404(allowed, pk=pk)
        require(isinstance(request.data, dict) and type(request.data.get("serial")) is int
                and request.data["serial"] == letter.serial
                and letter.state in ("Draft", "Changes requested", "Approved"),
                "Reopen the current editable letter before requesting a revision.")
        mode = provider()
        if mode == "off":
            return Response({"detail": "Writing assistance is off. Continue editing manually."}, status=503)
        req = prepare(request.data, letter.content)
        if mode == "openai":
            reserve_request(request.user.pk)
        try:
            result = suggest(req, mode, letter.content)
        except ProviderError as exc:
            timeout = str(exc) == "timeout"
            return Response({"detail": "The request timed out. Your draft is unchanged." if timeout else
                             "No usable revision was returned. Your draft is unchanged."},
                            status=504 if timeout else 502)
        get_object_or_404(allowed, pk=pk, serial=letter.serial)
        return Response(result, headers={"Cache-Control": "private, no-store"})
