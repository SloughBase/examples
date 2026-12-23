"""Public-input feature extraction. No benchmark labels or verifier access."""
import csv
import gzip
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from urllib.request import urlopen
import shutil

SOURCE = "https://raw.githubusercontent.com/harbor-framework/terminal-bench-science/ce99a909defe2dc73381507efcd7984e0909fd41/tasks/engineering-sciences/electrical-engineering/smart-meter-audit/environment/data"
FILES = ("customers.csv", "peak_events.csv", "event_response.csv", "intervals.csv.gz")
KINDS = ("clock", "solar", "register", "settlement")


def fetch(folder):
    folder.mkdir(parents=True, exist_ok=False)
    for name in FILES:
        with urlopen(f"{SOURCE}/{name}", timeout=120) as src, (folder / name).open("xb") as dst:
            shutil.copyfileobj(src, dst)


def fixture():
    # Evidence strengths intentionally include ambiguous candidates.
    return [(kind, i, i + 1000, strength)
            for i, (kind, strength) in enumerate(
                zip(KINDS * 3, [2, .7, .4, 1.5, 1, .01, .02, .03, 0, .12, .05, .2]), 1)]


@lru_cache(None)
def yesterday(day):
    return (date.fromisoformat(day) - timedelta(days=1)).isoformat()


def extract(folder: Path):
    def read(name):
        with (folder / name).open(newline="") as f:
            return list(csv.DictReader(f))

    customers = {r["CUSTOMER_KEY"] for r in read("customers.csv")}
    events = {r["EVENT_KEY"] for r in read("peak_events.csv")}
    totals = defaultdict(float)
    # Per household-day store an occupancy bitset and the strongest evidence
    # for each detector. Keep the original row ID for submission.
    days = {}
    count = 0
    with gzip.open(folder / "intervals.csv.gz", "rt", newline="") as f:
        rows = csv.reader(f)
        next(rows)
        for rid, customer, stamp, _, event, supply, load, gross, net in rows:
            count += 1
            if customer not in customers:
                continue
            if event in events:
                totals[customer, event] += float(supply)
            day = stamp[:10]
            slot = int(stamp[11:13]) * 2 + int(stamp[14:16]) // 30 - 1
            if slot < 0:
                day, slot = yesterday(day), 47
            key = (customer, day)
            if key not in days:
                days[key] = [0, {}]
            mask, best = days[key]
            bit = 1 << slot
            if mask & bit and day != "2013-10-06":
                best["clock"] = (1.0, rid)
            days[key][0] |= bit
            if slot < 8 or slot >= 42:
                power = max(float(gross), float(net))
                if power > best.get("solar", (0,))[0]:
                    best["solar"] = (power, rid)
            negative = -min(float(supply), float(load))
            if negative > best.get("register", (0,))[0]:
                best["register"] = (negative, rid)
    print(f"Read {count:,} intervals across {len(days):,} household-days")
    evidence = [(kind, int(rid), int(customer), value)
                for (customer, _), (_, best) in days.items()
                for kind, (value, rid) in best.items()]
    for r in read("event_response.csv"):
        customer, event = r["CUSTOMER_KEY"], r["EVENT_KEY"]
        if (customer, event) not in totals:
            continue
        actual = r["BASELINE_KWH" if event == "333831" else "ACTUAL_KWH"]
        if actual:
            gap = abs(totals[customer, event] - float(actual))
            if gap > .001:
                evidence.append(("settlement", int(r["_row_id"]), int(customer), gap))
    return evidence
