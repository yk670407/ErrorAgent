"""Offline benchmark or local anonymous trial summary. No network access."""
import json
import math
import sqlite3
import statistics
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path
import app
from core import update
from models import EXAMPLES


def latency(values):
    if not values:
        return None
    return dict(median_ms=round(statistics.median(values),3),
                p95_ms=round(sorted(values)[math.ceil(.95*len(values))-1],3))


def benchmark():
    import os
    for name in list(os.environ):
        if name.startswith("EA_") and name.endswith("_MODEL"):
            del os.environ[name]
    times=[]
    with tempfile.TemporaryDirectory() as tmp:
        app.DB=Path(tmp)/"test.db"
        app.init()
        for i in range(100):
            start=time.perf_counter()
            for rev,(action,data) in enumerate([("analyze",EXAMPLES[0]),("confirm",{}),
                                                ("generate",dict(n=1)),("solve",dict(answer="15"))]):
                s=app.api(dict(data,code=f"synthetic{i}",rev=rev,action=action))
            if s["scores"][:2]!=[94,93]:
                raise RuntimeError("Unexpected scores")
            times.append(1000*(time.perf_counter()-start))
    print("100 synthetic local workflows",latency(times))
    for seq in ("000111","111000","010101"):
        for eta in (.1,.2,.3):
            m=[100]
            for bit in seq:
                m=update(m,target=0) if bit=="1" else update(m,[1],eta=eta)
            print(seq,eta,round(m[0],3))


def summarize(states):
    sessions=[]
    ratings=[]
    times=[]
    correct=attempts=0
    for s in states:
        h=s["history"]
        practice=[x for x in h if x["target"] is not None]
        attempts+=len(practice)
        correct+=sum(x["correct"] for x in practice)
        times.extend(x["ms"] for x in h)
        if s["feedback"]:
            ratings.append(s["feedback"][-1]["ratings"])
        daily=any(x["target"] is None and not x["correct"] for x in h)
        sessions.append(daily and bool(practice) and bool(s["feedback"]))
    return dict(profiles=len(states),completed=sum(sessions),feedback_profiles=len(ratings),
                ratings_mean=[round(statistics.mean(x),2) for x in zip(*ratings)],
                practice_attempts=attempts,practice_correct=correct,analysis_latency=latency(times))


if __name__=="__main__":
    if sys.argv[1:]==["--benchmark"]:
        benchmark()
    else:
        codes=list(dict.fromkeys(sys.argv[1:]))
        if not codes or not app.DB.exists():
            sys.exit("Usage: python evaluate.py S01 S02 S03  |  python evaluate.py --benchmark")
        with closing(sqlite3.connect(app.DB)) as db:
            states=[app.read(db,c) for c in codes]
        print(json.dumps(summarize(states),indent=2))
        for code,s in zip(codes,states):
            if s["feedback"]:
                print(code,json.dumps(s["feedback"][-1]["comment"],ensure_ascii=False))
