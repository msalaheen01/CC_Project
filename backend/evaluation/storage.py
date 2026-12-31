import csv
import gzip
import json
from io import StringIO

from .models import Experiment
from .runner import experiment


def save(config):
    result = experiment(config)
    raw = json.dumps(result, separators=(",", ":"), allow_nan=False).encode()
    record = Experiment.objects.create(config=config, artifact=gzip.compress(raw, compresslevel=4, mtime=0))
    return record, result


def unpack(record):
    return json.loads(gzip.decompress(record.artifact))


def spreadsheet(result):
    out = StringIO()
    config = result["config"]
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

