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
    # A fresh fork of current main would inherit this marker and fail decide().
    lab.sql(f"UPDATE {lab.table} SET flagged=1 WHERE id=1")
    if lab.flags("main") != {1}:
        raise RuntimeError("Missing post-checkpoint marker")
    try:
        branches = lab.children(["strict", "sensitive"])
        results = lab.parallel([(branches[0], "all", .5), (branches[1], "all", .1)])
        if lab.flags("main") != {1}:
            raise RuntimeError("Replay changed the parent marker")
    finally:
        lab.sql(f"UPDATE {lab.table} SET flagged=0 WHERE id=1")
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
