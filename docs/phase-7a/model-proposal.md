# Phase 7A · Owner approval checkpoint

**Pending approval. No model files or inference dependencies have been downloaded or installed. No case or query data was sent externally.**

## Proposed local pilot

Use the English [sentence-transformers/all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) and the [quantized ONNX artifact listing](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/main/onnx). The model is listed under Apache-2.0. It produces 384-dimensional sentence embeddings. The model file model_quint8_avx2.onnx is about 23 MB. The tokenizer, configuration, notices and Python wheels require additional space. Preserve license and redistribution notices. Pin an immutable upstream revision and hashes before installation.

This is a small CPU candidate for English paraphrase retrieval. It offers a practical way to test whether searches about displacement find vacate orders and whether heating queries retrieve boiler issues. It may perform poorly on local terminology, negation, multilingual text, abbreviations or short titles. Quantization can change close rankings. No relevance advantage is assumed.

**Proposed environment.** Windows x64 with AVX2 support, no GPU. Verify CPU capability and matching Python wheels first. Reserve approximately 1 GB of available memory and 500 MB of disk for the pilot including runtime packages and caches. These are planning allowances, not measured minimums. Stop if this target is incompatible.

**Approval requested.** Permit a one-time download of the model, tokenizer, configuration and license plus installation of the CPU ONNX Runtime, tokenizers and NumPy in backend/.venv only. Resolve and pin versions in a separate optional requirements file. Prefer wheel-only installation. Avoid the full training stack and remote execution of model code. Keep weights outside Git. No system installs. No hosted inference, API keys, background downloads or network fallback.

## Proposed evaluation after approval

1. Verify the artifact manifest offline. Load local assets only. Expose just text to the encoder. Apply tokenizer truncation, attention-mask mean pooling and unit normalization. Document handling of long descriptions and benchmark chunking on development data before freezing.
2. Start with exact cosine search over the currently authorized, filtered title and description pairs. Keep case metadata out of embeddings. A 384-value float32 vector requires 1,536 bytes before overhead. Begin without a persistent shared index. In-memory reuse must bind model revision, preprocessing version and exact input text. Resolve authorization again for every request. Remove changed or deleted entries, and rebuild deterministically in case-ID order. A restart begins with no cached vectors. Fall back explicitly to keyword mode if unavailable.
3. Compare stand-alone semantic similarity and hybrid reciprocal rank fusion with the existing baselines. Tune thresholds, result cuts and fusion on development queries only. Avoid returning every item as a match simply because a nearest neighbor exists. Use visible records only, including for normalization and candidate cutoffs. Label similarity as similarity and show lexical evidence separately.
4. Measure cold build time, peak memory, on-disk size, single-record update and deletion time, warm median and p95 latency, precision, recall, nDCG@10 and all six signed count errors. Exercise edit, reassignment, revocation, deletion where supported, restart and rebuild tests. Freeze choices before evaluating reserved queries. Consider an independently authored blind set because these fictional splits share a corpus and author.
5. Treat vectors as sensitive derived data. Do not log query text, embeddings or document bodies. A similar case can be unrelated, and a missing result is not evidence that no case exists. No automated action follows a search.

## Phase 7B recommendation

First review the frozen retrieval results and disagreements with a human. Only consider future natural-language filters once date interpretation, outcome semantics, ambiguous terms and authorization have acceptance tests. Keep aggregate calculations deterministic and show the underlying case IDs. No Phase 7B or proactive detection work is included.
