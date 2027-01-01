"""Phase 6E design boundary only. No provider or automatic conversion from a case."""
from dataclasses import dataclass


@dataclass(frozen=True)
class VerifiedFact:
    # Local opaque citation, never an activity identifier or raw activity.
    citation: str
    attribution: str
    approved_sentence: str


@dataclass(frozen=True)
class PhrasingRequest:
    # Only explicitly authorized, de-identified text may cross this boundary.
    verified_facts: tuple[VerifiedFact, ...]
    approved_modules: tuple[str, ...]
    style: str
    length: str
    excluded_citations: tuple[str, ...]
    approved_instructions: str


@dataclass(frozen=True)
class SuggestedParagraph:
    module: str
    wording: str
    citations: tuple[str, ...]
