"""Audit compressed traces and independent denominators without rerunning policies."""
import gzip
import json
import csv
import sys
from pathlib import Path
from .study import ROOT, SEEDS, NAMES, SENS, config_for, inputs, manifest
from evaluation.v3.world import digest


def verify(folder, cohort):
    meta = json.loads((folder/f"{cohort}.json").read_text())
    assert all(meta[k]==v for k,v in manifest().items())
    with (folder/f"{cohort}.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    expected = len(SEEDS[cohort])*(7*len(NAMES)+(2*len(SENS) if cohort=="development" else 0))
    assert len(rows) == expected
    index = {(r["scenario"],int(r["seed"]),r["mode"],r["policy"]):r for r in rows}
    assert len(index)==expected
    with gzip.open(folder/f"{cohort}.jsonl.gz","rt") as f:
        for line in f:
            group = json.loads(line)
            s,i,k = group["scenario"],group["seed"],group["mode"]
            events = inputs(config_for(s,i,k),k)
            assert digest(events)==group["digest"]
            for name,cases in group["traces"].items():
                r = index.pop((s,i,k,name))
                assert len(cases)==len(events["cases"])==int(r["cases"])
                assert sum(bool(gaps) for _,gaps,_ in cases)==int(r["neglect_cases"])
                assert sum(len(gaps) for _,gaps,_ in cases)==int(r["neglect"])
                assert int(r["available"])==int(r["used"])+int(r["unused"])
                for letter,field in zip("RAUC",("review","agency","update","unattended")):
                    assert sum(letter in mask for _,gaps,_ in cases for _,mask in gaps)==int(r[field])
                for key in ("hard","promise","ordinary"):
                    assert int(r[key+"_due"])==sum(int(r[key+"_"+x]) for x in ("on_time","late","unfinished"))
                for pk,gaps,actions in cases:
                    assert len(gaps)==len({day for day,_ in gaps})
                    finished = [t for _,a,t,_,_ in actions if a in ("task","inquiry")]
                    assert len(set(finished))==len(finished)
    assert not index
    print(cohort,expected,"validated")


if __name__ == "__main__":
    verify(Path(sys.argv[2]) if len(sys.argv)>2 else ROOT,sys.argv[1])

