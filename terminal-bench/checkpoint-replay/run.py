import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab import main


def replay(lab):
    failed, = lab.children(["failed"])
    lab.sql(f"UPDATE {lab.table} SET flagged=1", failed)
    bad = lab.flags(failed)
    if bad != set(lab.original):
        raise RuntimeError("Failed to reproduce over-flagging")
    # Create these only after the bad write, from the original fork point.
    branches = lab.children(["strict", "sensitive"])
    results = lab.parallel([(branches[0], "all", .5), (branches[1], "all", .1)])
    if lab.flags(failed) != bad:
        raise RuntimeError("Replay overwrote the failed investigation")
    lab.compare([failed, *branches])
    summary = {}
    for b, ids in zip([failed, *branches], [bad, *results]):
        lab.submit(b + ".csv", ids)
        summary[b] = dict(flagged=len(ids), removed=len(bad - ids), fixture_f1=lab.score(ids))
    return summary


if __name__ == "__main__":
    main(replay)
