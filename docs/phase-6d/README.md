# Phase 6D · Thank-you letters

This local workflow prepares editable letters. It cannot send them. Use fictional information only.

## Setup

From the repository root, with the normal backend virtual environment and frontend installed, run the following commands. Start the app as described in the [project guide](../../README.md).

~~~powershell
$p = '.\backend\.venv\Scripts\python.exe'
& $p -m pip install -r backend\requirements.txt
& $p backend\manage.py migrate
& $p backend\manage.py seed_letters
~~~

The seed command skips existing demo case numbers. Use a supervisor or administrator to see all five examples. The fictional author has no login. Liaisons only see cases allowed by the normal case visibility rules. Use **All dates** for older examples.

## Acceptance walkthrough

1. Open **TKL Log**. Search for TKL-02 and open its letter link. Check that the repeated follow-ups are summarized once. The internal scheduling note is absent from the preview. Download the [draft example](sidewalk-draft.docx) or use **Download draft Word**.
2. Open TKL-05 through its case link. Choose **Create letter draft**. Enter an original issue. Write a shareable sentence directly into Assistance provided. The builder has no activity picker. Add custom text, reorder a module and compose. Change a sentence manually. Change another module and cancel regeneration. Check that the sentence survives. Explicitly reconcile the body with any changed modules.
3. Select an outcome, confirm the wording, then **Save letter**. Reopen it from the log. An active case permits draft export only. Try leaving with an unsaved edit. Cancel to keep editing or accept to discard it. Save before changing case status. Close the case using the normal case workflow and finalize the saved letter without requesting review. Verify that no new communication appears.
4. Open TKL-04 as an independent supervisor. Request changes with a comment. Edit, save and resubmit. A supervisor or administrator other than the author and latest submitter can approve. Edit an approved draft and save to verify that approval is superseded. Resubmit for approval or explicitly withdraw review.
5. Compare [TKL-01, confirmed heat restoration](heating-final.docx) with [TKL-03, referral only](referral-final.docx). Create a correction on either finalized letter. Change the letter-specific mailing address, reconfirm, save and finalize. Download both versions from history. The original address and first-finalization total stay unchanged.

## Implementation and reporting

[Letter API](../../backend/api/letters.py) · [Case builder and log](../../frontend/src/Letters.tsx) · [Verification](verification.md)

All endpoints use session permissions and case-scoped queries. GET and POST at `/api/letters/case/<id>/` load the workspace and start a draft. GET and POST at `/api/letters/<id>/` retrieve or act on one letter. Compose returns a proposed body without saving. Save validates the structured inputs and stores the body independently. State transitions use the saved content. Writes check the current serial in a transaction. Reload after a conflict and reconcile any local changes manually.

The responsible staff member is the original author. History records actors, comments, timestamps and versions. Each save or transition adds a snapshot of the letter content. Migration 0004 moves previously verified sentences into their modules and preserves the saved body. Earlier audit snapshots remain unchanged. A correction starts another version of the same letter. GET `/api/letters/<id>/word/0/` renders the saved current version. Positive version numbers render finalized snapshots only. The backend uses python-docx for editable paragraphs with US Letter dimensions. The office, date, address and signature are editable per letter. The preview and document use the same saved text with different date formatting. The final status means prepared. No letter operation writes activities, contacts, CARE reviews, status events or delivery records.

GET `/api/letters/` computes counters after access, search, author, category and current status filters. TKL reporting uses America/New_York for dates, month and year boundaries, including daylight saving changes. Timestamps remain stored in UTC. The default table shows letters created or first finalized during the month, sorted by original creation date. All dates expands the table only. Choose Outstanding (all dates) under Show to list unfinished letters from any month.

| Counter | Basis |
| --- | --- |
| Drafts created | Original letters created during the month, including those subsequently finalized |
| First finalized | Distinct letters first finalized during the month |
| Awaiting review | Month-created letters currently in review |
| Outstanding drafts | Month-created letters currently in Draft, Changes requested or Approved |
| Finalized YTD | First finalizations from January through the chosen month |
| Outstanding (all dates) | All unfinished letters, including in-review letters and unfinished corrections, regardless of creation month |

Current-state counts change as work progresses. They are not month-end snapshots. A pending correction retains the original first final date. Counts measure documents and have no role in staff scoring.

## Limitations

Staff must check confidentiality and factual accuracy, including free text. A manually edited body can retain content removed from a module until the author reconciles it. No automatic verification, autosave, review notification, physical dispatch or synchronization with downloaded copies is provided. The case timeline remains separate. Staff write content directly in modules or the body. Office defaults are local. The log processes visible rows in memory and staff filtering groups matching display names. History is protected through application routes, without tamper-proof storage. Re-exporting an older snapshot preserves text but future template changes could affect layout. Keep the prototype local.

## Proposed Phase 6E boundary

The [inert types](../../backend/api/letter_contract.py) describe a phrasing request with ordered staff-authored module titles and text, style, length and optional custom instructions. Suggested paragraphs contain a module name and wording. Keep recipient details, signatures, internal notes and case history outside this interface. There is no provider or automatic case mapping. Deterministic composition remains available. Any future assistance must leave review, finalization and delivery under staff control.
