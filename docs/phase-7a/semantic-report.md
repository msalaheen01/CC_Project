# Phase 7A local retrieval evaluation

Keep Keyword as the default. Semantic was the best discovery mode on the six held-out questions. Hybrid recovered the same number of relevant cases and included one more false match. **Review the matched cases before using counts.** No method returned the exact relevant set on any held-out question.

## Installation and acceptance

Use the project's normal Windows setup first. On the tested x64 AVX2 CPU with Python 3.13.17, run from the repository root. Only installation needs internet access.

~~~powershell
$p = '.\backend\.venv\Scripts\python.exe'
& $p -m pip install --only-binary=:all: -r backend\requirements-search.txt
& $p backend\install_search.py
~~~

Restart the application workers. The installer verifies the pinned [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) Apache 2.0 assets against [the manifest](../../backend/api/minilm.json) in backend/.search-model. The small quantized AVX2 ONNX model permits CPU inference without a provider key or GPU. See the [model rationale](model-proposal.md).

With the fictional demo fixtures and administrator login, open Case Intelligence, select Semantic and search for "outdoor lighting". Verify [Dark walkway](semantic.png) appears for its path lamps. Repeat in Hybrid, open the case, return and check the search controls. Compare Keyword and try the [structured filters](README.md). Missing or invalid model files cause a visible keyword fallback. No schema change is required.

## Data and index lifecycle

The server applies permissions and filters first. Only the query and case title plus description enter the local tokenizer and ONNX session. Runtime loads local files by path, checks tokenizer and model hashes, and disables telemetry. There is no remote fallback. Tests block Python socket connections during local inference. This is a regression check, not a system-wide network audit.

Each 256-token window includes two special tokens and overlaps the next by 32 content tokens. Windows run individually to isolate dynamic quantization. Mean pooling and L2 normalization produce 384 float32 values per window. The highest cosine similarity determines the case score. Queries are limited to 160 characters and use the first window. Hybrid combines keyword hits and qualifying semantic hits by summing 1/(60 + rank) with ranks starting at one. Counters cover the complete matching set before pagination.

Each process keeps one lazy in-memory index. On semantic search it checks IDs and text digests, replaces edits and drops entries absent from the authorized filtered scope. The server rechecks access and the filtered snapshot after inference. Changed inputs trigger fresh keyword results or access denial. No case index is saved to disk. Treat vectors as sensitive. Old entries may remain in memory until the next synchronization or restart. Restart all workers and repeat an unfiltered semantic search in the authorized scope to rebuild. Switching filters or users can cause repeated encoding.

## Frozen comparison

Eight development questions selected a cosine cutoff of 0.25 for both modes by maximum mean F1 across eight thresholds from 0.15 through 0.50. See [tuning](tuning.json), [development scores](development-comparison.json), [frozen inputs and code](frozen.json) and [held-out measurements](held-out-comparison.json). Six reserved questions used the same 23 visible fictional cases out of 24. Judgments were available for inspection. This was a query holdout with a shared corpus and no blind external review.

| Mode | Precision | Recall | nDCG@10 | False positives / misses | Exact counters | Mean absolute count error |
|---|---:|---:|---:|---:|---:|---:|
| Keyword | 41.7% | 25.0% | .270 | 3 / 13 | 14/36 | .861 |
| Semantic | 66.9% | 77.8% | .780 | 9 / 4 | 12/36 | .806 |
| Hybrid | 64.2% | 77.8% | .738 | 10 / 4 | 12/36 | .861 |

Precision and recall average full-set scores equally across queries, with zero precision for empty results. nDCG rewards early binary-relevant hits. Errors count query-case pairs. Each cell below gives exact matches out of six and mean absolute error in cases. Fixture labels isolate retrieval errors from CARE calculations.

| Counter | Keyword | Semantic | Hybrid |
|---|---:|---:|---:|
| Total | 1 / 1.67 | 0 / 1.50 | 0 / 1.67 |
| Open | 2 / 1.17 | 0 / 1.33 | 0 / 1.50 |
| Closed | 0 / 1.00 | 2 / .67 | 2 / .67 |
| Recorded resolved | 3 / .50 | 5 / .17 | 5 / .17 |
| Agency overdue | 4 / .33 | 3 / .50 | 3 / .50 |
| Review due | 4 / .50 | 2 / .67 | 2 / .67 |

For "families losing their homes" both vector modes found two of three cases and missed an eviction. Keyword found none. For "apartments without warmth" both found all three plus three extras including working heat. For "wheelchair access to buildings" Keyword got the total right by substituting case 22 for 9. Matching totals can conceal incorrect membership.

## Cost on the test machine

| Mode | Warm median ms | Warm p95 ms | Approx. CPU ms per query |
|---|---:|---:|---:|
| Keyword | 1.46 | 1.75 | 1.51 |
| Semantic | 1.07 | 1.21 | 1.67 |
| Hybrid | 2.69 | 2.98 | 3.18 |

These are means of query-level measurements over 50 repeats each, including warm index synchronization and fresh query encoding where applicable. They exclude database reads, CARE, network and rendering. Process CPU timing has coarse resolution. A small warm run cannot establish a production speed advantage.

Peak process memory rose from 50.57 MiB after Keyword to 132.52 MiB with MiniLM (+81.95 MiB). Raw vectors used 34.5 KiB. Assets used 22.45 MiB and optional installed packages approximately 140.76 MiB excluding pip cache. Model initialization including imports and verification took 232.64 ms. Initial indexing took 37.73 ms. Single edit, removal and addition synchronizations took 1.48, 0.02 and 1.55 ms respectively. ONNX uses two intra-op threads and one inter-op thread. Full scans, long descriptions and multiple worker caches can increase costs.

## Reproduction and verification

~~~powershell
& $p backend\manage.py benchmark_search --tune
& $p backend\manage.py benchmark_search
& $p backend\manage.py benchmark_search --split held-out
$env:INTELLIGENCE_SEMANTIC = '1'
& $p backend\manage.py test browser_check --settings=config.browser_settings
~~~

All 177 backend tests passed including nine focused tests covering access, changes during inference, index updates, rebuilds and fallback. Django checks, migration checks, pip check, frontend lint, production build and Edge regression suite passed. Direct and proxied health checks succeeded and anonymous search was denied through both routes. No paid calls or external case transfers occurred.

For Phase 7B review, collect a larger independent fictional test set covering negation, addresses and multi-issue reports. Measure end-to-end latency under concurrent use and evaluate counts separately before relying on automated reporting. Treat these six questions as previously evaluated in future experiments.
