# Proposed local processing and staff review

React uses only relative /api/ routes. Django REST Framework owns authorization, file policy, validation, normalization, duplicate checks and transactions. Only a backend service may call a local adapter. No client secret, model endpoint in React, arbitrary provider URL, model tool access, access to historical notes or network fallback. Use the same review component for manual entry, marks, OCR, handwriting recognition and hybrids. The pipeline below is a design, not an available endpoint.

| Stage | Boundary and acceptance behavior |
|---|---|
| 1. Capture | Authenticate a staff member and check intake permission before upload. Issue an opaque job ID and bind it to the actor. Require a fictional-data declaration. Allow manual entry instead. |
| 2. Validate | Begin with one image or one-page PDF. Check actual type, decoder success, bytes, decoded area and page count. Proposed pilot limits are 12 MiB, 20 megapixels and 30 seconds to decode. Reject encrypted, multi-page, active, malformed and embedded-file submissions. The reviewed blank is a separate trusted reference. Render only the visible page in isolation. |
| 3. Orient and assess | Inspect borders, clipping, blur, glare, contrast, perspective and rotation. Offer manual rotation or recapture. Derive cutoffs on development material, freeze them and log only reason codes. |
| 4. Recognize | Compare section bars, rule intersections, header and checkbox layout against the versioned definition. Reject wrong, ambiguous or incomplete templates. Do not use free-form extraction for a failed match. |
| 5. Register and crop | Rectify page corners and verify alignment independently on both sections. Preserve a private inverse transform. Supply each adapter only a permitted crop and field type. Keep the full page available to the authorized reviewer. |
| 6. Extract | A local worker receives image pixels with a random request token. No database credentials, paths, user identity, truth keys, neighboring answers or outbound network. A mark detector reads squares independently. Segment narratives by line, preserving order. No language-model correction of identity fields. |
| 7. Validate output | Treat every result as untrusted. Django assembles the envelope from the server's own registry and geometry, validates the schema, rejects unexpected keys and type changes, applies field-specific checks, then calls existing record validators only on staff-confirmed values. |
| 8. Surface uncertainty | Show missing, unreadable, ambiguous and unavailable separately. Any recognizer disagreement, conflicting marks, clipped content or suspect correction requires review. Never select a plausible digit or fill from another record. |
| 9. Human verification | Show crop, full-page context, literal reading, optional normalized preview, errors and method. Require positive review for every field including explicit absence. Show all category marks. Permit correction, dismissal, manual transcription or recapture. A changed crop invalidates prior approval. |
| 10. Submission | Review a proposed change list with constituent, optional contacts and address, case and any explicit assignment. Refresh role, scope, versions, catalog and duplicate candidates. Require a separate named staff confirmation. Only the deterministic backend may commit. |

## Interface invariants

Proposed job states are received, validated, registered, review required, confirmed, committed, cancelled, rejected and expired. Failed method loads and timeouts go to manual review if an approved image exists. Registration failure instead offers recapture or the existing manual form. No hidden queue retry may create a case. The UI receives a typed review proposal or safe failure code, never provider-native output. Adapters implement the same contract for one crop. Apply a hard timeout and output size cap. Do not load model-supplied code.

[Result schema](extraction.schema.json) uses JSON Schema 2020-12. The schema describes a registered page awaiting review. Pre-registration failures return no field data. A completed envelope requires all 22 keys, including six mark states. A single example field for an ambiguous unit follows.

```json
{
  "state": "uncertain",
  "exact_text": null,
  "normalized": null,
  "region": {"page": 1, "box": [425, 237, 570, 261]},
  "method": "htr",
  "engine": "pilot-reader",
  "revision": "example-only",
  "errors": ["ambiguous"]
}
```

- Observed stores the literal reading, not a verified fact. A field may be readable but fail format checks. Normalized remains null on errors. A normalization is a reversible preview, never a replacement for exact text.
- Missing means a visible blank. Illegible means writing is present but unreadable. Uncertain covers competing readings or correction marks. Unavailable means no reliable observation was possible. No method output can claim staff approval. For missing, illegible or unavailable, both values are null. For uncertain identifying fields discard the candidate and require manual entry. Never infer characters from likely names or other fields.
- A clear checkbox is observed and unselected. A marked one is selected. A smudge is uncertain. Staff confirms the full set. The engine identifier, pinned revision and processing configuration must resolve to the approved local registry, including all stages for a hybrid. The schema has no score property. A future calibrated score requires separate validation by field and capture type and a version change.
- Server checks beyond schema include exact template key membership, ordered bounds, correct expected crop, field lengths, state/error consistency, mark pair consistency, and allowed reversible transforms. Reject mismatched geometry, forged method metadata, unknown states and unsafe identifiers. Preserve Unicode and line endings for exact scoring. UI edits go into a separate review record keyed to the original result revision.

## Atomicity, duplicates and permissions

Existing [visibility rules](../../backend/api/access.py) and [serializers](../../backend/api/serializers.py) remain authoritative. A new intake job is private to its creator until an explicitly authorized reassignment. A case link additionally requires current case access. Limit duplicate candidate display to people the actor may see. Never leak an inaccessible person's existence through counts, suggestions or error text. Route ambiguous matches to a permitted reviewer without revealing hidden records. An email, name or address match alone cannot merge people.

On confirmation lock the draft, compare its version and use a unique submission token tied to that job, actor and confirmed payload. In one atomic operation create or explicitly reuse a permitted person, validate all child records and call existing case and ownership services. Reject stale approvals, abort all writes on any failure, and return the prior receipt on an identical replay. A conflicting replay is a review error. Independent existing POST routes do not collectively guarantee this transaction. Leave this commit path disabled pending implementation and review.

Extraction, corrections, letter drafts and model failures cannot create a meaningful review, constituent update, outreach, task, flag, assignment, acknowledgment or closure. Normal case creation may start ordinary clocks only after confirmation. Do not call CARE to prioritize the processing queue.
