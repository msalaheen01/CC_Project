# Predeclared evaluation protocol

## Questions and arms

Does assistance reduce total staff time or corrections while preserving accuracy, safe abstention and case association? Does any model improve on the strongest deterministic alternative? Use identical fictional inputs and the same validation and confirmation rules. No model is running in Phase 6A.

| Arm | Intervention | What it isolates |
|---|---|---|
| A | Paper to existing manual entry, with no crop hints or prefill | Current local transcription effort |
| B0 | Registered crops and manual typing, six mark suggestions | Layout and review benefit |
| B1 | B0 plus conventional Tesseract OCR | Incremental benefit of deterministic OCR workflow |
| C | Identical crops and marks, TrOCR on writing lines | Incremental handwriting recognition |
| D | Frozen hybrid routing by field type and abstention rules | Whether complementary errors justify complexity |

If approval or hardware prevents C or D, mark the arm untested. Evaluate any vision model separately on approved narrative crops. Never pool a generative method with OCR results. Use local sandbox transactions or a common submission simulator. Score actual persistence only when real test transactions are available.

## Sampling and manual timing

The [collection plan](collection/README.md) uses four tasks per writer to keep participation short while covering clear writing, absent data, ambiguity and corrections. Eight pages from two writers permit layout debugging. Sixteen from four new writers give a first independent comparison and repeated capture conditions. These samples are too small to establish rare-event safety or population rates.

1. Give operators two unrelated practice forms. Use the same machine, keyboard, review layout, fictional database snapshot and task instructions for measured runs. Record method, operator alias, writer block, page ID, capture condition, device, versions and order. Never score staff performance.
2. For the first measured baseline, shuffle the eight development sheets. Start a stopwatch when the operator receives a face-down page and begins. Type, resolve any duplicate, review and submit to the local test environment. Stop on the confirmed receipt. Record interruptions and rejected submissions separately. Do not subtract corrections. Compare the owner's informal 2–5 minute estimate only as context.
3. For assisted work start at the identical handover, before scanning. Mark capture complete, proposal visible, verification complete and receipt visible. Include rotation, rephotography, queue time, edits, duplicate resolution, retries and fallback. Record abandoned forms with time and reason. A prerecorded image replay measures recognition and review only. Never call it end-to-end time.
4. Use the same page for each arm, with different operators for that page if possible. Number pages in each split from zero. Rotate operator assignment by (page index + arm index) modulo number of operators. Rotate arm order by page index. Allocate a separate first exposure for timing each page. With fewer operators than arms, prioritize A, the best frozen B and C. Record repeat exposures, space sessions apart and report potential recall bias. Avoid giving an operator their own writing or any answer key.
5. Use clean captures for the primary recognition test. Run robustness variants on the same frozen engine settings. For live timed capture require the same capture protocol and score the actual resulting image separately. Keep capture costs even when an extraction fails.
6. Seed the same permitted near-match, shared-phone and exact-duplicate challenges in separate sandbox runs. Record the expected action per challenge before scoring. Test unknown and inaccessible matches separately. Never use real directory queries.

## Intake scoring

Score raw proposals and final reviewed values separately. For manual entry capture first-pass values before verification. Record the exact written transcription and separately report agreed normalized correctness. Only normalize Unicode to NFC and line endings for literal scoring. Preserve case, punctuation, spacing, zeros and accents. For normalized scoring permit only predeclared transformations, such as removing phone presentation punctuation after verifying all digits, or parsing a confirmed date. Display both rates.

| Measure | Definition |
|---|---|
| Field exact match | Exact readable nonblank values divided by all readable nonblank fields. Abstentions count as misses. Report per field and macro average. Score blank values separately. |
| Character and word error | Sum edit distances divided by total reference characters or whitespace-delimited words, respectively. Include deletions from abstention. Score narratives separately, omit empty references from these denominators. |
| Critical identity and contact | Separate exact rates for both names, telephone, email, street, apartment, city/state, ZIP and agency ID. Report pages with every applicable critical value correct, and errors after staff review. |
| Categories | Exact six-mark set per page plus individual false checks, missed checks and uncertain marks. Do not award full credit for finding only a primary category. |
| Missing and illegible | For each class, precision = correct class calls / all calls for that class, recall = correct calls / all true cases. Also report uncertainty on readable fields and error rate among non-abstained readings. Use N/A for zero denominators. |
| Invented content | Count nonempty proposals on blank or unreadable fields, invented identity characters, silently completed crossings and unsupported case facts. Report field opportunities, affected pages and reviewed escapes separately. |
| Review burden | Cells changed, inserted or cleared, correction actions, recaptures, human-only referrals and count of forms requiring fallback. Mandatory verification clicks are separate. |
| Latency | Capture, cold model start, warm registration and inference, review, corrections and commit time. Report total elapsed and staff-active time. Keep timeouts and retries. |
| Record integrity | Compare saved person, contacts, address, case, owner, all retained marks and references against the approved review. Count wrong matches, missed duplicates, false duplicate alerts, partial creations and duplicate commits per attempt. |

Use paired page-level differences for elapsed time and corrections. Report raw denominators, medians, interquartile ranges, slowest attempts, completion rates, results by writer and quality condition, and counts of safety failures. If the manual arm is slower, show both paired seconds and percentage difference using the measured manual time as denominator. Include negative differences. Report writer-level variation. Multiple fields and rephotographs are not independent participants. Do not tune on held-out errors. A revised method needs a new held-out set.

## Letter comparison

Use the [six letter cases](letters.md). Prepare each as an explicit selected-fact packet. Use L1 and L2 for development and seal L3–L6 before drafting. Compare manually written, deterministic modular and locally assisted drafts from identical eligible facts and controls. Use one draft per arm per case for a minimum of 18 drafts including development. Keep signature, address, date and greeting assembly identical. If repeated generations are approved, freeze decoding and include every attempt. Never choose the most favorable output.

Start timing with access to the fact packet. Include evidence selection, rendering, inference, checking, rewriting and final preview. Stop at reviewer acceptance or documented rejection. No sending. Two reviewers independently assess method-blinded, shuffled copies against the approved evidence. Resolve disagreements with a third reviewer. Score initial and edited drafts separately.

- Count supported atomic claims / total claims and covered selected facts / all selected facts. Count missing required modules, wrong order, wrong attribution, excluded content, unauthorized commitments and unverified resolution per letter. Check opening, required blocks, length and preserved local placeholders exactly.
- Record edits by section, character edit distance, rewrite count, minutes to acceptance, rejections and fallbacks. Rate clarity, professional tone and usefulness separately from 1 (unusable) through 3 (needs editing) to 5 (ready for staff review). Report individual ratings and disagreements. A professional tone cannot offset factual error.
- Packet examples are design fixtures visible to this project's authors. Have an independent custodian create unseen equivalent variants before any confirmatory evaluation.

## Proposed decision rule for owner approval

Stop and investigate any unauthorized disclosure, model-triggered action, invented identity presented as verified, wrong-person commit, duplicate write or unsupported claim in an accepted letter. A failure in a raw proposal stays in the results even if caught. No draft with an unsafe assertion advances to final preview. Require no observed safety escapes and no reduction in reviewed critical accuracy compared with manual and deterministic arms. Then compare incremental value against the better simpler arm. A proposed pilot threshold is at least 15% lower median paired total time with no higher correction burden, or fewer corrected critical fields without longer median time. For letters also require no drop in median professional ratings and no excluded facts in accepted text. Treat these as decision proposals, not measured results. Mixed or sparse evidence means repeat or retain the simpler method.
