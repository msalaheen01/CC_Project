from hashlib import sha256
from platform import python_version
from pathlib import Path
from time import perf_counter_ns
from types import SimpleNamespace

from care import recommendations
from .. import adapters
from ..runner import aggregate
from . import world
from .metrics import summarize
from .schedule import work
from .state import EpisodeCase


def revision():
    root = Path(__file__).resolve().parents[2]
    paths = [*root.glob("evaluation/**/*.py"), *root.glob("care/*.py"), root/"cases/shifts.py"]
    digest = sha256()
    for path in sorted(paths):
        if not path.name.startswith("test"):
            digest.update(path.relative_to(root).as_posix().encode())
            digest.update(path.read_text(encoding="utf8").encode())
    return digest.hexdigest()


def simulate(events, config, name):
    start = perf_counter_ns()
    policy = SimpleNamespace(pk=1, **adapters.parameters(), review_share=config["review_share"],
                             update_share=config["update_share"])
    cases, ledger, log = [], [], []
    elapsed = 0
    for day in range(config["days"]):
        for spec in events["cases"]:
            if spec["day"] == day:
                cases.append(EpisodeCase(spec, policy, config, events["seed"]))
        active = {c.pk:c for c in cases if c.start(day)}
        rows, grants, ns = work(active, events, config, policy, name, day)
        elapsed += ns
        ledger.extend(rows)
        log.extend(grants)
        for case in active.values():
            case.finish(day)
    result = summarize(cases, ledger, log, config)
    result["timing"] = dict(dispatch_ms=elapsed/1e6, simulation_ms=(perf_counter_ns()-start)/1e6)
    return result


def describe(config):
    if recommendations.VERSION != "1.1":
        raise RuntimeError("Simulation 3.0 requires the CARE 1.1 reference implementation.")
    versions = {**adapters.VERSIONS, world.REFERENCE:recommendations.VERSION}
    versions = {name:versions[name] for name in config["policies"]}
    manifest = dict(engine=world.ENGINE, python=python_version(), metrics=world.METRICS, schema=world.SCHEMA, source=revision(),
                    policies=versions, config=config, parameters=adapters.parameters(), inputs=[],
                    clock="shift completion" if config["timed"] else "inclusive daily",
                    generator="legacy" if config["profile"]=="parity" else "keyed-1")
    reference = config["policies"][0]
    manifest.update(reference=reference, start="2030-01-07T09:00:00Z")
    return manifest


def check_manifest(config, archived):
    """Reject accidental drift before persisting a replay of a saved manifest."""
    from rest_framework.exceptions import ValidationError

    expected = describe(config)
    if any(archived.get(k) != v for k, v in expected.items() if k != "inputs"):
        raise ValidationError("Manifest differs from this code, environment or configuration.")
    inputs = [dict(seed=seed, digest=world.digest(world.generate(config, seed)))
              for seed in range(config["seed"], config["seed"]+config["runs"])]
    if archived.get("inputs") != inputs:
        raise ValidationError("Replayed exogenous inputs differ from the manifest.")


def experiment(config):
    manifest = describe(config)
    versions = manifest["policies"]
    runs = []
    for seed in range(config["seed"], config["seed"]+config["runs"]):
        events = world.generate(config, seed)
        entry = dict(seed=seed, digest=world.digest(events))
        manifest["inputs"].append(entry)
        results = {name:simulate(events, config, name) for name in versions}
        if world.digest(events) != entry["digest"]:
            raise ValueError("Exogenous data changed")
        runs.append(dict(events=events, results=results))
    summary = {p:aggregate([run["results"][p]["metrics"] for run in runs]) for p in versions}
    return dict(version=world.ENGINE, config=config, versions=versions, synthetic=True, manifest=manifest,
                runs=runs, summary=summary, metric_version=world.METRICS,
                limitations="Synthetic assumptions only. Daily decisions, fixed estimates and no real-office calibration.")

