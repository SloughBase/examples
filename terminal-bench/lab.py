"""Shared SloughBase environment for the three examples."""
import argparse
import csv
import json
import math
import re
import subprocess
import signal
from runner_lifecycle import run_workers, terminate
from pathlib import Path
from uuid import uuid4

from meter import KINDS, extract, fetch, fixture


class Lab:
    def __init__(self, args):
        self.args = args
        self.out = args.out
        self.run = "meter_" + uuid4().hex[:10]
        self.table = self.run + "_audit"
        self.real = bool(args.data or args.download)
        self.sql("SELECT 1")
        self.out.mkdir(parents=True, exist_ok=False)
        if args.download:
            args.data = self.out / "data"
            fetch(args.data)
        rows = extract(args.data) if self.real else fixture()
        self.sql(f"""CREATE TABLE {self.table} (
            id bigint PRIMARY KEY, kind text, source_id bigint, customer bigint,
            strength double precision, flagged bigint)""")
        values = []
        for i, (kind, rid, customer, value) in enumerate(rows, 1):
            if kind not in KINDS or not math.isfinite(value):
                raise ValueError("Invalid evidence")
            values.append(f"({i},'{kind}',{rid},{customer},{value},0)")
        if not values:
            raise ValueError("No candidate rows")
        for i in range(0, len(values), 500):
            self.sql(f"INSERT INTO {self.table} VALUES " + ",".join(values[i:i+500]))
        self.original = self.read("main")
        result = self.fork("point", "main")
        self.point = re.search(r"fork_point_id (\S+)", result).group(1)
        self.save("checkpoint", dict(table=self.table, fork_point=self.point,
                                     source="upstream" if self.real else "fixture"))
        print(self.table, self.point, len(rows), "candidates", flush=True)

    def sql(self, query, branch="main"):
        db = "slough" if branch == "main" else f"slough${branch}"
        return subprocess.check_output(
            ["psql", "-XqAt", "-v", "ON_ERROR_STOP=1", "-d",
             f"postgresql://127.0.0.1:{self.args.port}/{db}"],
            input=query + ";\n", text=True).splitlines()

    def fork(self, *cmd):
        return subprocess.check_output(
            ["slough", "fork", *cmd, "--http", f"127.0.0.1:{self.args.http}"], text=True)

    def children(self, names):
        branches = [f"{self.run}_{name}" for name in names]
        self.fork("children", self.point, "--names", ",".join(branches))
        return branches

    def read(self, branch):
        result = {}
        for line in self.sql(f"SELECT * FROM {self.table} ORDER BY id", branch):
            i, kind, rid, customer, strength, flag = line.split("|")
            result[int(i)] = dict(kind=kind, row=int(rid), customer=int(customer),
                                  strength=float(strength), flag=int(flag))
        return result

    def save(self, name, value):
        (self.out / f"{name}.json").write_text(json.dumps(value, indent=2) + "\n")

    def decide(self, branch, role, threshold):
        rows = self.read(branch)
        if rows != self.original:
            raise RuntimeError("Child did not inherit the checkpoint")
        eligible = {i: r for i, r in rows.items() if role == "all" or r["kind"] == role}
        request = dict(branch=branch, role=role, threshold=threshold, candidates=eligible)
        if self.args.agent:
            work = self.out / branch
            work.mkdir()
            answer = json.loads(subprocess.check_output(
                [self.args.agent.resolve()], cwd=work, text=True,
                input=json.dumps(request), timeout=1800))
            if not isinstance(answer, list) or any(type(i) is not int or i not in eligible for i in answer):
                raise ValueError("Expected a JSON list of eligible integer IDs")
            chosen = set(answer)
        else:
            chosen = {i for i, r in eligible.items() if r["strength"] >= threshold}
        if chosen:
            ids = ",".join(map(str, sorted(chosen)))
            self.sql(f"UPDATE {self.table} SET flagged=1 WHERE id IN ({ids})", branch)
        observed = self.flags(branch)
        if observed != chosen:
            raise RuntimeError(f"Child write mismatch on {branch}: "
                               f"missing={sorted(chosen - observed)}, "
                               f"unexpected={sorted(observed - chosen)}")
        return chosen

    def flags(self, branch):
        return {int(x) for x in self.sql(f"SELECT id FROM {self.table} WHERE flagged=1", branch)}

    def compare(self, branches):
        query = " UNION ALL ".join(
            f"SELECT '{b}' AS worker, id FROM {self.table}${b} WHERE flagged=1"
            for b in branches)
        (self.out / "compare.sql").write_text(query + ";\n")
        result = {b: set() for b in branches}
        for line in self.sql(query):
            b, i = line.split("|")
            result[b].add(int(i))
        self.save("comparison", {b: sorted(ids) for b, ids in result.items()})
        return result

    def parallel(self, jobs):
        results = run_workers(self.args.workers, lambda job: self.decide(*job), jobs)
        branches = [job[0] for job in jobs]
        observed = self.compare(branches)
        if [observed[b] for b in branches] != results:
            raise RuntimeError("Branch isolation check failed")
        return results

    def submit(self, name, ids):
        flags = set()
        for i in ids:
            r = self.original[i]
            table = "event_response" if r["kind"] == "settlement" else "intervals"
            flags.add((table, r["row"]))
        with (self.out / name).open("x", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["table", "_row_id"])
            writer.writerows(sorted(flags))

    def score(self, ids):
        if self.real:
            return None
        truth = {1, 2, 3, 4, 5, 12}
        return round(2 * len(ids & truth) / (len(ids) + len(truth)), 5)


def main(example):
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--port", type=int, default=5433)
    p.add_argument("--http", type=int, default=8080)
    p.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    p.add_argument("--agent", type=Path, help="trusted JSON policy executable")
    p.add_argument("--keep", action="store_true")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--data", type=Path)
    src.add_argument("--download", action="store_true")
    if example.__name__ == "rollouts":
        p.add_argument("--count", type=int, default=32, choices=range(2, 129), metavar="2..128")
    signal.signal(signal.SIGTERM, terminate)
    lab = Lab(p.parse_args())
    try:
        summary = example(lab)
        if lab.read("main") != lab.original:
            raise RuntimeError("Worker changed the parent")
        lab.save("summary", summary)
        print(json.dumps(summary, indent=2))
    finally:
        if not lab.args.keep:
            lab.fork("discard-cohort", lab.point)
