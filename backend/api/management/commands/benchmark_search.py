"""Development-only, fictional retrieval benchmark. No access to office records."""
import json
from math import ceil, log2
from pathlib import Path
from statistics import mean, median
from time import perf_counter_ns

from django.conf import settings
from django.core.management.base import BaseCommand

from api.intelligence import lexical, terms, totals


def literal(rows, query):
    return sorted((r for r in rows if query.casefold() in r["title"].casefold()
                   or query.casefold() in r["description"].casefold()), key=lambda r: -r["id"])


def keyword(rows, query):
    q = terms(query)
    scores = [(lexical(q, row["title"], row["description"])[0], row) for row in rows]
    return [r for score, r in sorted(scores, key=lambda pair: (-pair[0], -pair[1]["id"])) if score]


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
    for _ in range(50):
        start = perf_counter_ns()
        rank(rows, query)
        timings.append((perf_counter_ns()-start)/1e6)
    return dict(query=query, ranked=ids, extra=sorted(set(ids)-hits),
                missed=sorted(set(relevant)-hits), precision=len(hits)/len(ids) if ids else 0,
                recall=len(hits)/len(relevant), ndcg10=dcg/ideal,
                median_ms=round(median(timings), 4), p95_ms=round(sorted(timings)[ceil(.95*len(timings))-1], 4),
                counts=actual, expected=truth, delta={k: actual[k]-truth[k] for k in truth})


class Command(BaseCommand):
    help = "Evaluate title and description matching on the fictional development split"
    requires_system_checks = []

    def handle(self, **options):
        root = settings.BASE_DIR.parent / "docs/phase-7a"
        records = json.loads((root/"cases.json").read_text("utf8"))
        rows = [r for r in records if r["authorized"]]
        queries = json.loads((root/"development.json").read_text("utf8"))
        report = {}
        for rank in (literal, keyword):
            results = [evaluate(rank, rows, **query) for query in queries]
            metrics = {key: round(mean(r[key] for r in results), 4)
                       for key in ("precision", "recall", "ndcg10", "median_ms", "p95_ms")}
            report[rank.__name__] = dict(visible=len(rows), macro=metrics, results=results)
        self.stdout.write(json.dumps(report, indent=2))
