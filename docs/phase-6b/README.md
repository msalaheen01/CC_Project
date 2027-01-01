# Phase 6B · Fictional intake benchmark

[Decision 6B](decision.md) · [Template](../phase-6a/template.md) · [Collection](../phase-6a/collection/README.md) · [Review schema](../phase-6a/extraction.schema.json)

Run from the repository root in a dedicated PowerShell session under the authorized operator's private account. Use an encrypted, unsynced workspace. Keep the key out of the Django server, Vite, source, shell history and screenshots. No web upload, database or server is needed. Use Python 3.13+ on Windows for private directory creation. The backend environment pins the official SDK and transport, Pillow for in-memory image preparation and jsonschema for the existing Draft 2020-12 contract.

~~~powershell
$p = '.\backend\.venv\Scripts\python.exe'
& $p -m pip install -r backend\requirements.txt
& $p backend\manage.py benchmark_intake init
& $p backend\manage.py test api.test_intake
~~~

## Prepare the development inputs

1. Use only P01–P08 from the original blank and development cards. Obtain consent for the intended processing. Inspect every page for correct labels, bars, orientation, visible boundaries, fictional entries and absence of real details, signatures, bystanders and background identifiers. The acknowledgment cannot detect personal information. Stop and isolate suspected real data.
2. Inside the ignored `backend/.intake-private/development/` put exactly one file per capture, e.g. `P01-clean.jpg` and `P01-variant.png`. Use lowercase .jpg, .jpeg or .png, single frame, up to 12 MiB and 20 million pixels. Keep the actual capture condition and writer block in the custodian manifest. Never change a capture under an existing ID. Related variants are paired observations. The command applies EXIF orientation and composites onto white in a fresh RGB PNG without source metadata (32 MiB limit). No PDF upload, deskew, auto-registration or recompression to JPEG. Correct untagged rotation manually before freezing the inputs.
3. **Holdout** P09–P24 stays with an independent custodian offline outside the workspace. Use the same capture names and separate label storage there. The command rejects those IDs. Never rename them into development. Freeze prompt, model snapshot, preparation, scoring, data manifest and review decisions before a separately approved evaluation.
4. For manual timing have the owner transcribe independently, including corrections under a consistent timing protocol. Save `manual/P01-clean.json` with keys `milliseconds` (positive integer) and `fields` (the entire [blank fields object](blank-fields.json) filled in). Keep timed entry blind to truth and other outputs.
5. Only at scoring time stage `truth/P01-clean.json` containing the filled fields object alone. Two independent readers adjudicate each capture as described in 6A. Do not use intended card values as truth. Keep corrections, original intentions and any disagreements separately. Remove truth before another extraction session. The separate folders share an OS identity and do not enforce reviewer separation.

Use every key. For observed values preserve literal spacing, spelling and line breaks. Use marked or clear for each observed box. For missing, uncertain, illegible or unavailable use JSON null for exact_text. The blank file is a starter, never ground truth by default.

~~~json
{"state":"observed","exact_text":"00123"}
~~~

## Run and compare

~~~powershell
$cmd = @('backend\manage.py','benchmark_intake')
$id = @('--document','P01-clean','--synthetic','--run','v1')
& $p @cmd extract @id --provider mock
& $p @cmd extract @id --provider manual
# Optional, only with trusted Tesseract on PATH and a registered Letter scan
& $p @cmd extract @id --provider ocr
# After staging adjudicated truth, repeat score for each completed provider
& $p @cmd score @id --provider manual
~~~

The mock always returns missing. Tesseract reads 16 fixed template crops via stdin with a 10-second timeout each. Check alignment yourself. Aspect ratio is only a coarse guard. Empty reads and all marks abstain. There is no automatic fallback or OCR installation. Test fixtures use blank digital images, scripted responses and mocked OCR. They measure neither handwriting accuracy nor time saved.

## First live test, only after explicit owner approval for spending

External processing defaults off. Inspect one eligible clean development scan and confirm volunteer permission for full-page external processing. Use a dedicated restricted project key and check the budget. In the isolated backend session above, only after approval, run the following once. Do not use this session to launch the website.

~~~powershell
$secure = Read-Host 'Project key' -AsSecureString
try {
    $env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $secure).Password
    $env:INTAKE_OPENAI_ENABLED = '1'
    $env:INTAKE_PAID_APPROVED = '1'
    $env:INTAKE_MODEL = 'gpt-5.4-mini-2026-03-17'
    & $p @cmd extract @id --provider openai
} finally {
    Remove-Item Env:OPENAI_API_KEY, Env:INTAKE_OPENAI_ENABLED, Env:INTAKE_PAID_APPROVED, Env:INTAKE_MODEL -ErrorAction SilentlyContinue
    $secure.Dispose()
}
~~~

Inspect failures and compare every field to the page privately. Then stage truth and run `& $p @cmd score @id --provider openai`. Recheck support and pricing before changing INTAKE_MODEL. The [model page](https://developers.openai.com/api/docs/models/gpt-5.4-mini) lists image input, Responses and Structured Outputs. The command uses a [Base64 image](https://developers.openai.com/api/docs/guides/images-vision) at high detail, a 4096 output token cap, 60-second SDK timeout and zero automatic retries to avoid duplicate spending. Timeout is a transport limit, not a billing guarantee.

The [strict schema](../../backend/api/intake/contract.py) uses only the transcription subset of 6A because the full contract has conditional constraints and trusted local metadata. The server binds identifiers, template boxes, method and errors, applies conservative trimming and mark mapping, and validates the whole proposal. [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) constrain shape. A plausible invention can still pass. Treat all text as untrusted and all proposals as requiring review. No confidence scores, contact repair, actions or record creation.

## Read the exports

Pair private results/ and scores/ JSON by document, provider and run. An exclusive result reservation blocks retries, including failures and interrupted jobs. Run labels are 1–16 lowercase ASCII letters or digits. Inspect billing before authorizing a new run. Do not run purge concurrently. Purging removes replay protection. Freeze inputs and archive the code revision and configuration privately per experiment.

* Results include model, prompt revision, preparation, wall milliseconds, optional manual milliseconds, tokens, estimated USD, failure code and, on success, review proposal. Failure scores carry the failure separately. Count them in the attempt denominator. Interrupted reservations require investigation.
* Scores compare exact state and literal value across 22 fields. Readable exact uses observed truth only. Critical errors cover names, telephone, email, street, apartment, city/state, ZIP and agency reference. Review omissions, abstentions, wrong values and unsupported answers separately. Unsupported means a value without readable evidence. Check incorrect readings manually for possible fabrication. Correct uncertainty and illegibility get separate labels.
* Character and word rates sum per-field Levenshtein edits over readable non-mark reference lengths, using Unicode characters and whitespace-split words. Abstention on readable text counts as deletion. Null indicates no denominator. Review unsupported additions on blanks separately. Keep clean and variant results separate. Processing latency alone cannot establish labor savings.
* For the pinned snapshot the [standard rates](https://developers.openai.com/api/docs/models/gpt-5.4-mini) in USD per million tokens give `((input - cached) × 0.75 + cached × 0.075 + output × 4.50) / 1000000`. Reported input includes image tokens. Unknown pricing or unavailable usage yields null. Reconcile with project billing, including unsuccessful calls.

## Retention and limitations

Images stay in memory during preparation. The local source remains unless --delete-source is passed on successful extraction. Review and delete private artifacts promptly. The operator must explicitly run the age sweep below, measured from file modification in minutes. It covers recognized development sources, manual entries, labels, temporary results, exports and reservations. Use 0 only to delete **all** matching files. Verify deletion, including originals, device copies and backups. There is no scheduler, secure erasure or automatic access expiry. Follow [6A retention limits](../phase-6a/governance.md) from actual capture time, including earlier withdrawal. Restrict existing folders manually before use. Git ignore is no access control.

~~~powershell
& $p @cmd purge --minutes 1440
~~~

OpenAI [data controls](https://developers.openai.com/api/docs/guides/your-data) describe default abuse monitoring retention up to 30 days with exceptions. Responses uses store=false here to disable response storage. This does **not** guarantee zero retention. Special controls require eligibility and approval. Flagged images can be retained for manual safety review even under Zero Data Retention. Local deletion does not erase vendor copies.

Only fictional prototype research is authorized. Government records require separate legal, privacy, security, procurement and records review, approved vendor controls, managed devices, enforced isolation and access controls, reviewed retention and deletion, audit and incident procedures, and independent verification before any operational use.
