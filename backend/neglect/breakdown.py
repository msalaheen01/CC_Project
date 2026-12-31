"""Post-study descriptive decomposition. No refit or change to selection."""
import csv
import gzip
import json
import sys
from pathlib import Path
from .study import ROOT, inputs, config_for


def export(folder):
    with gzip.open(folder/"held.jsonl.gz","rt") as stream, (folder/"priority.csv").open("x",newline="") as dest:
        writer = csv.writer(dest)
        writer.writerow(["scenario","seed","policy","priority","cases","any_gap","review_gap",
                         "agency_gap","update_gap","no_attempt","review_days","any_days","weekend_days"])
        for line in stream:
            group = json.loads(line)
            s,i = group["scenario"],group["seed"]
            specs = inputs(config_for(s,i,"main"),"main")["cases"]
            for name,trace in group["traces"].items():
                for priority in ("low","medium","high"):
                    data = [gap for pk,gap,_ in trace if specs[pk-1]["priority"]==priority]
                    writer.writerow([s,i,name,priority,len(data),sum(bool(g) for g in data),
                                     *(sum(any(k in mask for _,mask in g) for g in data) for k in "RAUC"),
                                     sum("R" in mask for g in data for _,mask in g),
                                     sum(len(g) for g in data),sum(d%7>=5 for g in data for d,_ in g)])


if __name__=="__main__":
    export(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT)

