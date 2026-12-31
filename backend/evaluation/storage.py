import csv
import gzip
import json
from io import StringIO

from .models import Experiment
from .runner import experiment
from .v3 import runner as v3, world


def save(config):
    result = v3.experiment(config) if config.get('engine') == world.ENGINE else experiment(config)
    raw = json.dumps(result, separators=(",", ":"), allow_nan=False).encode()
    record = Experiment.objects.create(config=config, artifact=gzip.compress(raw, compresslevel=4, mtime=0))
    return record, result


def unpack(record):
    return json.loads(gzip.decompress(record.artifact))


def spreadsheet(result):
    out = StringIO()
    config = result["config"]
    if "manifest" in result:
        writer = csv.writer(out)
        keys = list(next(iter(result["summary"].values())))
        writer.writerow(["engine", "metrics", "seed", "policy", "version", "manifest", "limitations",
                         "priority_metrics", "dispatch_ms", "simulation_ms", *keys])
        for run in result["runs"]:
            for name, data in run["results"].items():
                writer.writerow([result["version"], result["metric_version"], run["events"]["seed"],
                                 name, result["versions"][name], json.dumps(result["manifest"]),
                                 result["limitations"], json.dumps(data["priorities"]),
                                 data["timing"]["dispatch_ms"], data["timing"]["simulation_ms"],
                                 *(data["metrics"][k] for k in keys)])
        return out.getvalue()
    metrics = list(result["summary"]["CARE"])
    writer = csv.writer(out)
    writer.writerow(["synthetic", "version", "scenario", "seed", "policy", "policy_version",
                     "config", "limitations", *metrics, *["delta_"+k for k in metrics]])
    for run in result["runs"]:
        for name, data in run["results"].items():
            writer.writerow(["Synthetic", result["version"], config["scenario"], run["events"]["seed"],
                             name, result["versions"][name], json.dumps(config), result["limitations"],
                             *(data["metrics"][k] for k in metrics),
                             *(data.get("change", {}).get(k) for k in metrics)])
    return out.getvalue()

