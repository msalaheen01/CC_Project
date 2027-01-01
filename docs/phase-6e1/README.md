# Phase 6E.1 · Simplified letter builder

[Before](before.png) · [After](after.png) · [Proposed letter](proposal.png) · [AI disabled](offline.png)

The screenshots show the actual editor in headless Edge on a fictional case. Before and after use the same issue and template wording. The original editor measured 3,135 pixels high and the revised one measured 1,132 at the same 1,069-pixel width. This is a layout comparison only. The proposal screenshot uses a scripted response. The offline screenshot uses an off-state response and the real template composer.

## What changed

New drafts start with all six modules available and none selected. Only selected modules show text fields. Existing drafts retain their saved selections and text. The input panel and editable preview sit together on desktop and stack at narrow widths. Letter details opens local address, heading, opening, closing and signature controls. More editing tools holds improvements, shortening, expansion, custom editing and paragraph regeneration.

Generate TKL makes one request for the body and separate outcome. The tkl_v2 instructions cover rough notes and warn against overstating assistance. The preview keeps recipient and office fields local. Acceptance updates the editor. Saving, review, confirmation, closure requirements, correction history, exports and reporting follow the existing workflow. No activity selection or added verification step is required.

## Acceptance walkthrough

1. Start the normal application and open a fictional case. Choose **Create letter draft**. With default settings, check that **AI is off** appears. Enter an issue and enable Additional details. Type a sentence and select **Compose from modules**. Edit the body in the preview. Check that selecting and deselecting a module keeps the notes but removes that module from the next composition.
2. For a free control check use the [local mock setup](../phase-6e/README.md#manual-walkthrough). Reload the saved draft or open a new one. Confirm Professional and Concise defaults. Try the issue “the footbridge railing” with Staff follow-ups notes “called twice, asked for inspection date” and Additional details “shared schedule”. Select Assistance only. Check or edit the separate outcome in the preview.
3. Choose Warm and Standard. Enter “Emphasize follow-up efforts.” Click **Generate TKL** once. The mock joins notes without applying style. Compare with the current draft, edit the proposal and reject it. Confirm the prior body is intact. Generate again and accept. Confirm the preview changes without saving. The scripted browser test separately exercises a polished sample response.
4. Open **More editing tools**, select a paragraph and regenerate it. Edit and accept the suggestion. Check that other paragraphs remain unchanged. Use **Compose from modules** to rebuild the template body. Review the replacement warning. This leaves outcome wording separate.
5. Cancel navigation and browser refresh with unsaved edits. Verify the editor retains them. Use the existing factual confirmation, save, download draft Word and optionally submit for review. Finalize only after case closure and review completion or withdrawal. Check past versions and first-finalization counts in the log.

## Verification and limits

All 168 backend tests passed, including 12 focused writing tests. Django checks, migration checks, pip check, frontend lint, production build and the isolated Edge browser suite passed. The browser covered selection and exclusion, controls, cancellation, failure recovery, editing, rejection, acceptance, disabled fallback, save and export, review submission and withdrawal, navigation and refresh. The editor passed a horizontal overflow check at 390 pixels. A mocked SDK test took a corrected letter from rough notes through save, independent approval, finalization and Word export. Prior version access, counters and case activities were unchanged.

The local mock does not demonstrate language quality. The deterministic fallback assembles text literally, so fragments may need editing. Disabled module text already copied into the body must be removed before editing externally. Regex checks and Structured Outputs cannot guarantee de-identification or factual accuracy. The existing [privacy, opt-in and per-user limits](../phase-6e/README.md) still apply. No paid calls were made. The [14-scenario evaluation](../phase-6e/evaluation.md) remains for the owner.
