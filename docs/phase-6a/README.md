# Phase 6A • Local intake and controlled thank-you letters

**Decision requested** — approve a measured, fictional pilot before approving any AI dependency. Start with manual entry and registered field crops, then compare a handwriting reader on the same crops. For letters, establish the staff-edited deterministic version first. Retain an AI step only if it improves reviewed results enough to justify its cost and risk.

Staff describe a standard handwritten form followed by re-entry in Council Connect. The owner's estimate of two to five minutes per intake is context for planning. No independent office timing, accuracy, adoption, reduction in neglect or savings has been established. The prototype ends at local test records. It does not interact with Council Connect.

| Read or use | Purpose |
|---|---|
| [Original and field map](template.md) · [region definition](templates/intake-v1.json) | Measured page geometry, mapping decisions and gaps |
| [Architecture and review](architecture.md) · [result contract](extraction.schema.json) | Processing boundaries, error states and confirmation |
| [Safeguards and abuse tests](governance.md) | Storage, deletion, access and failure behavior |
| [Candidate comparison](methods.md) | Hardware observed locally, licensing and benchmark order |
| [Collection guide](collection/README.md) | Printing, writer separation and scoring truth |
| [Evaluation protocol](evaluation.md) | Manual baseline, scoring, decision criteria |
| [Thank-you letter design](letters.md) | Fact status, module controls and comparison cases |

## What exists today

Phase 6A produced documents, static data, an inspected original and copy cards. The [current DRF access code](../../backend/api/access.py) scopes visible cases and people. The [existing serializers](../../backend/api/serializers.py) validate operational writes. [CARE](../../backend/care/) remains independent. Staff can still work manually with no keys. There is no intake upload, model runtime, new permission, retention job, letter composer or applied schema change in this phase. The designs below are requirements for later work. No real records were opened. No model or API purchase, download of weights or external document transmission took place.

## Owner decisions before implementation

1. Confirm the original revision and whether the date means paper intake or case opening. Choose the primary category rule, treatment of additional categories, storage of preferences, assistance and reference codes, and who may resolve an uncertain match. Approve the default of no silent information loss.
2. Approve or revise the fictional volunteer protocol, isolated storage, retention limits, supervisor exception process and who will hold the answer keys. Decide whether translated or non-Latin handwriting is in scope. The first pilot covers English-script entries only.
3. Approve evaluation gates and the minimum useful time or accuracy improvement **before** opening the held-out set. Approve any package, runtime, model revision and license review separately. No external fallback.
4. Confirm the opening convention, authorized signatures and letterhead, required wording, allowed attribution and second review policy. Decide whether any model should be tested for prose after reviewing template-only output.

## Recommended Phase 6B sequence, contingent on approval

- Start in a disposable evaluation workspace independent of office and CARE data. Freeze template v1 and print a development sample. Collect manual baselines, verify volunteers can use the card instructions and check registration using blank and marked pages.
- Build the review interface first with a no-model adapter, strict result parser, explicit missing states, simulated transaction preview and scoped draft access. Prove retry, revocation, expiry, no-egress and log-redaction tests before processing scans. Fail closed if isolation cannot be established.
- Compare crop-only assistance and deterministic mark reading against manual work. Add local Tesseract after package review. Run TrOCR on the same lines only after approval. Decide on a small vision model only for residual failures. Freeze the best development configurations, then run the blinded comparison once.
- Separately prototype deterministic TKL modules on fictional evidence cards. Review omission, attribution and exclusion failures before deciding whether to benchmark constrained local prose. Defer operational commits, provider integration and delivery pending separate review.
- Report paired outcomes and errors, including unsuccessful attempts. If benefit is unclear, retain the simpler working path. No CARE ranking, simulation baseline or operational clock changes belong to this plan.
