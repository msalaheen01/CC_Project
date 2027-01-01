"""Offline, fictional retrieval benchmark. No access to office records."""
import json
from math import ceil, log2
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns, process_time_ns

from django.conf import settings
from django.core.management.base import BaseCommand

from api.intelligence import MIN_SIMILARITY, rank_documents, totals


def peak_bytes():
    import sys
    if sys.platform != "win32":
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    import ctypes as ct

    class Memory(ct.Structure):
        _fields_ = [("size", ct.c_uint32), ("faults", ct.c_uint32),
                    ("peak", ct.c_size_t), ("rest", ct.c_size_t * 7)]

    memory = Memory()
    handle = ct.c_void_p(-1)  # current process
    if not ct.windll.psapi.GetProcessMemoryInfo(handle, ct.byref(memory), ct.sizeof(memory)):
        raise ct.WinError()
    return memory.peak


def measure_build(docs):
    from api.semantic import Encoder, Index, ROOT
    before = peak_bytes()
    start = perf_counter_ns()
    index = Index(Encoder())
    loaded = perf_counter_ns()
    index.sync(docs)
    built = perf_counter_ns()
    resources = dict(initial_peak_bytes=before, indexed_peak_bytes=peak_bytes(),
                     assets_bytes=sum(f.stat().st_size for f in ROOT.iterdir() if f.is_file()),
                     vectors_bytes=sum(v.nbytes for _, v in index.entries.values()),
                     load_ms=(loaded-start)/1e6, build_ms=(built-loaded)/1e6)
    changed = [(*docs[0][:2], docs[0][2]+" Updated."), *docs[1:]]
    for name, batch in (("edit", changed), ("delete", docs[1:]), ("add", docs)):
        start = perf_counter_ns()
        index.sync(batch)
        resources[name+"_ms"] = (perf_counter_ns()-start)/1e6
    return index, resources


def evaluate(rank, rows, query, relevant):
    expected = [r for r in rows if r["id"] in relevant]
    assert len(expected) == len(relevant) > 0
    matches = rank(rows, query)
    ids = [r["id"] for r in matches]
    hits = set(ids).intersection(relevant)
    dcg = sum(1/log2(i+2) for i, key in enumerate(ids[:10]) if key in hits)
    ideal = sum(1/log2(i+2) for i in range(min(10, len(relevant))))
    actual = totals(matches)
    truth = totals(expected)
    timings = []
    cpu = process_time_ns()
    for _ in range(50):
        start = perf_counter_ns()
        rank(rows, query)
        timings.append((perf_counter_ns()-start)/1e6)
    cpu_ms = (process_time_ns()-cpu)/50e6
    return dict(cpu_ms=cpu_ms, query=query, ranked=ids, extra=sorted(set(ids)-hits),
                missed=sorted(set(relevant)-hits), precision=len(hits)/len(ids) if ids else 0,
                recall=len(hits)/len(relevant), ndcg10=dcg/ideal,
                median_ms=round(median(timings), 4), p95_ms=round(sorted(timings)[ceil(.95*len(timings))-1], 4),
                counts=actual, expected=truth, delta={k: actual[k]-truth[k] for k in truth})


def compare(rank, rows, queries):
    results = [evaluate(rank, rows, **query) for query in queries]
    metrics = {key: round(mean(r[key] for r in results), 4)
               for key in ("precision", "recall", "ndcg10", "median_ms", "p95_ms", "cpu_ms")}
    errors = {key: [r["delta"][key] for r in results] for key in results[0]["delta"]}
    metrics["count_mae"] = {k: mean(map(abs, v)) for k, v in errors.items()}
    metrics["exact_counts"] = sum(v.count(0) for v in errors.values())
    metrics["count_cells"] = len(results)*len(errors)
    metrics["exact_sets"] = sum(not r["extra"] and not r["missed"] for r in results)
    return dict(macro=metrics, results=results)


class Command(BaseCommand):
    help = "Compare retrieval on local fictional data only"
    requires_system_checks = []

    def add_arguments(self, parser):
        parser.add_argument("--split", choices=("development", "held-out"), default="development")
        parser.add_argument("--tune", action="store_true")

    def handle(self, split, tune, **options):
        from django.core.management.base import CommandError
        if tune and split != "development":
            raise CommandError("Tuning is limited to development.")
        root = settings.BASE_DIR.parent / "docs/phase-7a"
        records = json.loads((root/"cases.json").read_text("utf8"))
        rows = sorted((r for r in records if r["authorized"]), key=lambda r: -r["id"])
        lookup = {r["id"]: r for r in rows}
        docs = [(r["id"], r["title"], r["description"]) for r in rows]
        queries = json.loads((root/(split+".json")).read_text("utf8"))
        report = dict(split=split, visible=len(rows), threshold=MIN_SIMILARITY)
        if not tune:
            report["keyword"] = compare(
                lambda _, q: [lookup[pk] for pk, _ in rank_documents(docs, q, "keyword")], rows, queries)
        index, report["resources"] = measure_build(docs)
        if tune:
            scores = {q["query"]: index.scores(docs, q["query"]) for q in queries}
            for method in ("semantic", "hybrid"):
                report[method] = {}
                for threshold in (.15, .20, .25, .30, .35, .40, .45, .50):
                    f1 = []
                    for q in queries:
                        query = q["query"]
                        ranked = rank_documents(docs, query, method, scores[query], threshold)
                        ids = {pk for pk, _ in ranked}
                        f1.append(2*len(ids.intersection(q["relevant"]))/(len(ids)+len(q["relevant"])))
                    report[method][threshold] = round(mean(f1), 5)
        else:
            def method_rank(method):
                def rank(_rows, query):
                    scores = index.scores(docs, query)
                    return [lookup[pk] for pk, _ in rank_documents(docs, query, method, scores)]
                return rank

            for method in ("semantic", "hybrid"):
                report[method] = compare(method_rank(method), rows, queries)
            report["resources"]["final_peak_bytes"] = peak_bytes()
        self.stdout.write(json.dumps(report, indent=2))
