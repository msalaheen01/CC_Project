# Phase 6E · Optional writing assistance

[Evaluation guide](evaluation.md) · [Fictional examples](examples.json) · [Verification](verification.md) · [Existing TKL workflow](../phase-6d/README.md)

## Manual walkthrough

1. The default backend shows **AI is off** in editable letters. Compose from modules, edit the body and save as usual. Review, correction, finalization and Word export need no provider.
2. For a free interface check, stop the local Django server and run the commands below in a dedicated PowerShell session. Keep the existing frontend running. The mock only echoes a draft or joins supplied text. It exercises controls without testing writing quality.
3. Sign in, open a fictional case and create a draft. Enter the issue and modules from L02. Leave the recipient and signature in their usual local fields. Select Assistance only. Use **Compose from modules**. New writing controls start at Professional and Concise.
4. Click **Generate TKL**. Edit the proposed wording, then reject it. The current text stays intact. Open **More editing tools** and try **Regenerate paragraph** on the second paragraph. Edit and accept. Only that paragraph changes. Use **Compose from modules** and confirm to restore the template body. This does not reset the separate outcome field.
5. Try **Improve existing draft**, **Shorten**, **Expand using existing facts only** and **Apply custom writing instruction**. Compare the current and proposed text. Change the original issue while a proposal is open to exercise the stale proposal warning. Reject and request again.
6. Accept a proposal and inspect the local preview. Use the existing outcome confirmation and Save letter. Open the Word download and check its text. Saving changes to an approved letter supersedes approval. The AI cannot save, approve, finalize or deliver anything. Stop the test backend with Ctrl+C and restart normally.

~~~powershell
$env:TKL_PROVIDER = 'mock'
try {
    .\backend\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000 --noreload
} finally {
    Remove-Item Env:TKL_PROVIDER -ErrorAction SilentlyContinue
}
~~~

## Live test only after the owner approves spending

Use a private backend-only shell, restricted project key, a project budget and a dedicated fictional test database. Do not expose this development server to a network. All signed-in users with editable case access on this server can trigger charges. Restrict access to approved testers. Never use real records. Do not set the intake switches. No new dependencies or migrations are required beyond the project setup.

The [pinned GPT-5.4 mini model](https://developers.openai.com/api/docs/models/gpt-5.4-mini) supports Responses and Structured Outputs. Check availability, pricing and schema support before overriding TKL_MODEL. The backend requires the explicit OpenAI selection, spending approval, fictional-only setting and a nonempty backend key. Leave OPENAI_LOG unset. Any missing gate disables assistance. There is no automatic external fallback.

~~~powershell
$secure = Read-Host 'Restricted OpenAI project key' -AsSecureString
try {
    $env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $secure).Password
    $env:TKL_PROVIDER = 'openai'
    $env:TKL_PAID_APPROVED = '1'
    $env:TKL_FICTIONAL_ONLY = '1'
    $env:TKL_MODEL = 'gpt-5.4-mini-2026-03-17'
    .\backend\.venv\Scripts\python.exe backend\manage.py runserver 127.0.0.1:8000 --noreload
} finally {
    Remove-Item Env:OPENAI_API_KEY, Env:TKL_PROVIDER, Env:TKL_PAID_APPROVED, Env:TKL_FICTIONAL_ONLY, Env:TKL_MODEL -ErrorAction SilentlyContinue
    $secure.Dispose()
}
~~~

Start with L09. Review one response before continuing. The missing outcome should remain blank. Stop on unsupported claims, disclosures or unexpected cost. Stop the server and restart with the default settings after the session. Never put credentials in Vite settings, screenshots, logs, Git or the browser.

## Data boundaries and limitations

POST `/api/letters/<id>/suggest/` uses session authentication, CSRF and existing case visibility. It checks the saved serial and editable state before the call, then rechecks visibility and serial. No network request holds a database write transaction. The [writing endpoint](../../backend/api/letter_writing.py) uses the [versioned instructions and output schema](../../backend/api/letter_contract.py) and [shared SDK transport](../../backend/api/structured_ai.py). No activity selection, retrieval, chat, tools or automated actions are available.

* Generation sends issue, enabled module wording, selected outcome and writing preferences. Editing also sends the body. Paragraph editing sends only one paragraph and preferences. Custom instructions apply to each request. Keep them free of identifying information. Disabled modules stay out of the provider data. Remove excluded content from all other fields, especially the edited body. Some exact duplicates and common management exclusions are blocked, but paraphrases and other exclusions can escape detection.
* The case number, recipient fields, address, signature, salutation, office, date and staff identity stay local. Basic checks look for obvious contacts and exact saved identity strings. They cannot guarantee de-identification. Never include names, account numbers, contact details, confidential notes or identifying combinations in free text. This prototype has no authorization for government data.
* Responses use store=false, a 30-second SDK transport timeout, 2,048 output tokens and zero automatic retries. Cancel stops the browser waiting and discards the result. It cannot guarantee cancellation of a transmitted request or prevent charges. The per-user limit below is not a spending ledger or a global budget. [OpenAI data controls](https://developers.openai.com/api/docs/guides/your-data) describe default abuse-monitoring retention up to 30 days with exceptions. Disabling storage does not guarantee zero retention.
* [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) constrain the response format. Local checks reject malformed output, missing required openings, unexpected outcomes, new numeric tokens and some unsafe wording. These conservative checks can reject valid text and miss subtle errors. Check source, certainty, dates, commitments, omissions and exclusions yourself. Neither regex checks nor Structured Outputs can guarantee de-identification or factual accuracy.
* Suggestions remain in browser memory until rejected, accepted or discarded. Accept updates editable text and resets the existing confirmation. The usual save and audit rules apply. No separate prompt archive is created. The template restores only the body. The staff-selected outcome, header and closing remain separately editable.

## Live request limit

By default, each signed-in user can make six live writing attempts per clock minute across all letters. To adjust this, set `$env:TKL_REQUESTS_PER_MINUTE = '3'` in the backend shell before startup. Invalid or nonpositive settings disable live writing. The limit applies after access and input checks and before provider dispatch. Failed calls and timeouts count because an attempt may already have incurred a charge. A blocked request returns HTTP 429 with Retry-After in seconds. Continue editing locally or wait until the next minute. Mock and template operations do not consume the allowance.

This prototype uses the Django cache. The default local cache is per process, can evict entries and resets on restart. Adjacent minute windows allow short bursts. Multiple workers would need a shared cache with atomic add and increment for a shared count. Keep provider-side budget controls in place.
