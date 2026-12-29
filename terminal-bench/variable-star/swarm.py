# /// script
# requires-python = ">=3.11"
# dependencies = ["astropy>=6", "scipy>=1.12"]
# ///
"""Run three trusted workers on the public variable-star-vetting inputs."""
import argparse
import csv
import io
import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
from urllib.request import urlopen
from uuid import uuid4

import numpy as np
from astropy.timeseries import LombScargle

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner_lifecycle import run_workers, terminate

REV = "f81afac4f11048e77a15dfc8fb1dbfb897fea0ce"
URL = (f"https://raw.githubusercontent.com/harbor-framework/terminal-bench-science/{REV}/"
       "tasks/physical-sciences/astronomy/variable-star-vetting/environment/data")
IDS = range(1, 101)
MODES = ("combined", "red", "green")
HEADER = ["target_name", "classification", "Main physical period (day)"]
LABELS = set("RRab RRc RRd MIRA EA EB EW DSCT CST".split()) | {"RS CVn"}


def read_curve(i):
    name = f"target_{i}.csv"
    if args.data:
        data = (args.data / name).read_bytes()
    else:
        for attempt in range(4):
            try:
                with urlopen(f"{URL}/{name}", timeout=30) as response:
                    data = response.read()
                break
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
    rows = []
    for r in csv.DictReader(io.StringIO(data.decode())):
        values = [float(r[k]) for k in ("time", "mag", "e_mag")]
        if r["band"] not in ("g", "r", "i") or not all(map(math.isfinite, values)):
            raise ValueError(name)
        rows.append(values + [r["band"]])
    if not rows:
        raise ValueError(name)
    return json.dumps(rows, separators=(",", ":"))


def sql(query, branch="main"):
    db = "slough" if branch == "main" else f"slough${branch}"
    return subprocess.check_output(
        ["psql", "-XqAt", "-F", "|", "-v", "ON_ERROR_STOP=1", "-d",
         f"postgresql://127.0.0.1:{args.port}/{db}"], input=query+";\n", text=True
    ).splitlines()


def fork(*command):
    return subprocess.check_output(
        ["slough", "fork", *command, "--host", f"127.0.0.1:{args.http}"], text=True
    )


MIN_BAND = 30


def predict(rows, mode):
    """Illustrative period search and rough labels, deliberately simple."""
    band = np.array([r[3] for r in rows])
    t, y, err = np.array([r[:3] for r in rows]).T
    for b in set(band):
        y[band == b] -= np.median(y[band == b])
    mask = band == {"red": "r", "green": "g"}.get(mode, "")
    if mask.sum() >= MIN_BAND:
        t, y, err = t[mask], y[mask], err[mask]
    err = np.maximum(err, 0.005)
    if np.std(y) < 1.3 * np.median(err):
        return "CST", 0.0
    freq, power = LombScargle(t, y, err).autopower(
        minimum_frequency=0.002, maximum_frequency=24, samples_per_peak=4, method="fast")
    p = 1 / freq[np.nanargmax(power)]
    if p > 60:
        return "MIRA", p
    if np.quantile(y, .98) > 1.7 * abs(np.quantile(y, .02)):
        return "EA", 2*p
    if p < .2:
        return "DSCT", p
    if p < .45:
        return "RRc", p
    if p < 1:
        return "RRab", p
    return "RS CVn", p


def external_predictions(curves, mode):
    # Run a trusted launcher, which can dispatch the actual agent to a sandbox.
    work = args.out / mode
    data = work / "data"
    data.mkdir(parents=True)
    for i, rows in curves.items():
        with (data / f"target_{i}.csv").open("x", newline="") as f:
            csv.writer(f).writerows([["time", "mag", "e_mag", "band"], *rows])
    subprocess.run([args.agent.resolve(), mode], cwd=work, check=True, timeout=28800)
    with (work / "output.csv").open(newline="") as f:
        reader = csv.reader(f)
        if next(reader) != HEADER:
            raise ValueError(f"Incorrect header for {mode}")
        results = {}
        for name, label, days in reader:
            if name in results:
                raise ValueError(f"Duplicate target {name}")
            results[name] = label, float(days)
    if set(results) != {f"target_{i}" for i in IDS}:
        raise ValueError(f"Wrong target set for {mode}")
    return {i: results[f"target_{i}"] for i in IDS}


def worker(mode):
    branch = f"{run}_{mode}"
    lines = sql(f"SELECT id, samples FROM {table} ORDER BY id", branch)
    curves = {int(i): json.loads(samples) for i, samples in (s.split("|") for s in lines)}
    if set(curves) != set(IDS):
        raise RuntimeError(f"Incomplete inputs on {branch}")
    predictions = (external_predictions(curves, mode) if args.agent else
                   {i: predict(rows, mode) for i, rows in curves.items()})
    updates = []
    for i, (label, days) in predictions.items():
        if label not in LABELS or not math.isfinite(days) or days < 0 or (days == 0) != (label == "CST"):
            raise ValueError((mode, i, label, days))
        updates.append(f"UPDATE {table} SET label='{label}', days={days:.15g} WHERE id={int(i)}")
    sql("BEGIN;\n" + ";\n".join(updates) + ";\nCOMMIT", branch)
    print(branch, "finished", flush=True)
    if args.agent or mode == "combined":
        return set()
    band = {"red": "r", "green": "g"}[mode]
    return {i for i, rows in curves.items() if sum(r[3] == band for r in rows) < MIN_BAND}


def agree(a, b):
    return a[0] == b[0] and math.isclose(a[1], b[1], rel_tol=.02)


def collect(fallbacks):
    query = f"""SELECT c.id,c.label,c.days,r.label,r.days,g.label,g.days
        FROM {table}${run}_combined c
        JOIN {table}${run}_red r ON c.id=r.id
        JOIN {table}${run}_green g ON c.id=g.id ORDER BY c.id"""
    print(query)
    rows = [line.split("|") for line in sql(query)]
    if [int(row[0]) for row in rows] != list(IDS):
        raise RuntimeError("Incomplete branch results")
    if sql(f"SELECT count(*) FROM {table} WHERE label IS NOT NULL OR days IS NOT NULL") != ["0"]:
        raise RuntimeError("Unexpected changes on main")
    output, audit = [], []
    for i, *fields in rows:
        votes = [(fields[j], float(fields[j+1])) for j in (0, 2, 4)]
        skipped = [int(i) in missing for missing in fallbacks]
        valid = [v for v, skip in zip(votes, skipped) if not skip]
        support = [0 if skip else sum(agree(a, b) for b in valid)
                   for a, skip in zip(votes, skipped)]
        winner = support.index(max(support))
        name = f"target_{i}"
        output.append([name, *votes[winner]])
        audit.append([name, *fields, MODES[winner], max(support), *skipped[1:]])
    columns = [f"{m}_{k}" for m in MODES for k in ("label", "days")]
    for filename, header, data in [
        ("comparison.csv", ["target_name", *columns, "chosen", "support", "red_fallback", "green_fallback"], audit),
        ("output.csv", HEADER, output),
    ]:
        with (args.out / filename).open("x", newline="") as f:
            csv.writer(f).writerows([header, *data])
    print("Targets with no agreeing pair:", sum(r[8] == 1 for r in audit))
    print("Saved", args.out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--agent", type=Path, help="trusted executable launcher, called once per branch")
    parser.add_argument("--data", type=Path, help="local directory of 100 target CSVs")
    parser.add_argument("--out", type=Path, required=True, help="new directory")
    parser.add_argument("--port", type=int, default=5433)
    parser.add_argument("--http", type=int, default=8080)
    args = parser.parse_args()
    run = "stars_" + uuid4().hex[:10]
    table = run + "_curves"
    signal.signal(signal.SIGTERM, terminate)
    print("Run", run, flush=True)
    sql("SELECT 1")
    args.out.mkdir(parents=True, exist_ok=False)
    with ThreadPoolExecutor(8) as pool:
        curves = list(pool.map(read_curve, IDS))
    sql(f"CREATE TABLE {table} (id bigint PRIMARY KEY, samples text, label text, days double precision)")
    for start in range(0, 100, 10):
        values = ",".join(f"({j+1},'{curves[j]}')" for j in range(start, start+10))
        sql(f"INSERT INTO {table} (id,samples) VALUES {values}")
    point = fork("point", "main")
    print(point)
    key = re.search(r"fork_point_id (\S+)", point).group(1)
    try:
        print(fork("children", key, "--names", ",".join(f"{run}_{m}" for m in MODES)))
        collect(run_workers(3, worker, MODES))
    except BaseException:
        fork("discard-cohort", key)
        raise
