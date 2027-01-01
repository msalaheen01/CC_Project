from .contract import MARKS, REGIONS

CRITICAL = {"first_name", "last_name", "telephone", "email", "street_address",
            "apartment", "city_state", "zip_code", "agency_reference"}


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nxt = [i]
        for j, y in enumerate(b, 1):
            nxt.append(min(nxt[-1]+1, row[j]+1, row[j-1]+(x != y)))
        row = nxt
    return row[-1]


def score(truth, fields):
    outcomes = {}
    edits = dict(character=[0, 0], word=[0, 0])
    for key in REGIONS:
        expected, actual = truth[key], fields[key]
        a, b = expected["state"], actual["state"]
        x, y = expected["exact_text"], actual["exact_text"]
        if a == b and x == y:
            label = "correct_" + a
        elif b == "observed":
            label = "incorrect" if a == "observed" else "unsupported"
        elif b == "missing":
            label = "omission" if a == "observed" else "wrong_state"
        else:
            label = "abstained" if a == "observed" else "wrong_state"
        outcomes[key] = label
        if a == "observed" and key not in MARKS:
            for unit, ref, pred in (("character", x, y or ""),
                                    ("word", x.split(), (y or "").split())):
                edits[unit][0] += distance(ref, pred)
                edits[unit][1] += len(ref)
    correct = {k for k, v in outcomes.items() if v.startswith("correct_")}
    readable = sum(t["state"] == "observed" for t in truth.values())
    matched = list(outcomes.values()).count("correct_observed")
    return dict(outcomes=outcomes, critical_errors=sorted(CRITICAL - correct),
                categories_exact=MARKS <= correct, exact=len(correct)/len(REGIONS),
                readable_exact=matched/readable if readable else None,
                readable_count=readable, edits=edits,
                **{unit+"_error_rate": n/d if d else None for unit, (n, d) in edits.items()})
