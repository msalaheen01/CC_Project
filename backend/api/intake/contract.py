"""Only transcription comes from the provider. Bind provenance locally."""
import json
import re
from pathlib import Path

from jsonschema import Draft202012Validator

BASE = Path(__file__).resolve().parents[3] / "docs/phase-6a"
TEMPLATE = json.loads((BASE / "templates/intake-v1.json").read_text("utf8"))
REGIONS = TEMPLATE["regions"]
REVIEW = Draft202012Validator(json.loads((BASE / "extraction.schema.json").read_text("utf8")))
STATES = REVIEW.schema["$defs"]["field"]["properties"]["state"]["enum"]
REQUIRED = {"first_name", "last_name", "preferred_language", "issue_description"}
MARKS = {k for k in REGIONS if k.startswith("category_")}
FORMATS = {
    "zip_code": r"[0-9]{5}(-[0-9]{4})?",
    "email": r"[^@\s]+@[^@\s]+\.[^@\s]+",
    "telephone": r"\+?[0-9() .-]{7,24}",
}


def obj(props):
    return {"type": "object", "additionalProperties": False,
            "required": list(props), "properties": props}


WIRE = obj({key: obj({
    "state": {"type": "string", "enum": STATES},
    "exact_text": {"type": ["string", "null"], **(
        {"enum": ["marked", "clear", None]} if key in MARKS else {})},
}) for key in REGIONS})
VALIDATOR = Draft202012Validator(WIRE)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


def validate(data):
    if not VALIDATOR.is_valid(data):
        raise ValueError
    for key, item in data.items():
        value = item["exact_text"]
        if item["state"] == "observed":
            if not value or not value.strip() or len(value) > (3000 if key in (
                    "issue_description", "requested_assistance") else 256):
                raise ValueError
            value.encode("utf8")
        elif value is not None:
            raise ValueError
    return data


def proposal(data, job, method, engine, revision):
    fields = {}
    selected = sum(data[k]["exact_text"] == "marked" for k in MARKS)
    for key, item in validate(data).items():
        state, text = item["state"], item["exact_text"]
        errors = {"uncertain": ["ambiguous"], "illegible": ["quality"],
                  "unavailable": ["method_failure"]}.get(state, [])
        if state != "observed" and key in REQUIRED:
            errors.append("required_missing")
        normal = text.strip() if text else None
        if normal and key in FORMATS and not re.fullmatch(FORMATS[key], normal):
            errors.append("bad_format")
        if key in MARKS:
            normal = {"marked": "selected", "clear": "unselected"}.get(text)
            if not selected:
                errors.append("required_missing")
            elif selected > 1 and text == "marked":
                errors.append("conflict")
        fields[key] = {**item, "normalized": None if errors else normal,
                       "region": {"page": 1, "box": REGIONS[key]["box"]},
                       "method": method, "engine": engine, "revision": revision,
                       "errors": errors}
    result = dict(contract="extraction/1.0", template=TEMPLATE["id"], job_id=job,
                  status="review_required", fields=fields)
    if not REVIEW.is_valid(result):
        raise ValueError
    return result
