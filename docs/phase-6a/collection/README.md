# Collecting fictional handwriting

**No handwriting has been collected.** The printable cards provide intended entries for volunteers. They are not intake forms. Print 24 copies of the [unchanged original](../templates/Constituent_Intake_Form.pdf) at actual size on Letter paper and one copy of each card. Keep headings, lines and checkboxes unchanged.

| Access | Printable copy cards | Intended field values |
|---|---|---|
| Development, P01–P08 | [8 cards](development-cards.pdf) | [Development targets](development-targets.json) |
| Custodian only, P09–P24 | [16 local cards](held-out-cards.pdf) | [Local held-out targets](held-out-targets.json) |

The local held-out deliverables are deliberately ignored by Git. Transfer them to separate, access-controlled offline custody before anyone tunes an extractor. If a developer has seen the final prompts, reserve fresh equivalent profiles with independent writers for any confirmatory study. These files are not a secure vault. The worker must never receive this checkout, cards, answer keys, split metadata, participant roster or scoring outputs.

## Writer instructions

1. Invite the owner and five other volunteers if available. Use six anonymous blocks of four consecutive cards. Blocks 1–2 are development, 3–6 are reserved. One person completes one block. Keep writers and all variations of their pages in one split. Replace any missing block with another unique volunteer, or report a smaller feasibility set. Never claim writer independence with only one writer.
2. Explain optional participation, withdrawal, purpose and deletion first. Copy only fictional values. Leave bracketed blanks empty. Use the provided fictional staff name and initials. Do not sign, add personal notes or write the profile ID on the page. Make the indicated marks in the original boxes. Keep the copy card out of view of the camera.
3. Each block includes a clear entry, omitted details and abbreviations, joined writing with ambiguous characters and a longer multi-category case with a struck-through unit and correction. Ask writers to use natural variations. Have two reviewers rate actual legibility independently. If no genuinely difficult writing results, report that gap rather than relabel clean writing.
4. Use a private label on the storage envelope. Assign an opaque random scan ID at capture. Never encode names, split, case type or answer in filenames. Keep the allocation key in a different directory under a different account. Scans go outside Git and outside this directory.

All names and places are invented. ZIP 00000 is deliberately non-deliverable. Do not use it to benchmark live postal validation. Telephone values use the [reserved fictional 555 range](https://www.nanpa.com/numbering/555-line-numbers). Email uses [IANA example domains](https://www.iana.org/help/example-domains). No contact attempt is permitted.

## Reproducible capture and scoring

Use one clean 300 dpi grayscale scan per handwritten sheet. Keep all page corners visible. Make one additional capture per sheet. Use the position within the four-card block and the block number, counting from one. Choose the condition at index (position + block − 2) modulo 4 from the following zero-based list.

0. Photograph with a clockwise quarter-turn.
1. Photograph at a modest angle with a visible shadow across one writing region.
2. Scan at 150 dpi with low contrast.
3. Photograph under uneven side lighting with a slight counterclockwise tilt.

Keep equipment, distances, orientations and lighting notes constant within conditions. Record deviations and actual quality. Remove metadata before use. This yields 24 independent sheets from six writers and 48 related captures if completed. Each condition appears once per writer. Count captures from the same page as paired observations. The primary comparison uses the 24 clean pages. The paired variants test robustness. Separate optional font-rendered or digitally degraded controls into their own synthetic-only report. They cannot replace real writing.

The cards describe what a writer was asked to enter. Two reviewers independently transcribe what is actually visible before seeing model output. Resolve disagreements with a third reviewer. Record intended value, literal visible text, accepted normalized value, visibility, all marks, superseded text and final intended correction separately. Keep copying mistakes as annotations. A damaged capture may be illegible even if the clean scan reveals its answer. Use it for abstention scoring without expecting reconstruction. Record unclear crossings as uncertain. Never give the answer to the reviewer performing timed entry.

Freeze the dataset manifest, adjudicated labels, scoring policy, versions and development choices before opening the held-out set. The evaluation operator provides the extractor with pixels only and sends outputs to a separate scorer after processing. Use the [retention plan](../governance.md). No uploads, chat transcription, training reuse or shared drive.
