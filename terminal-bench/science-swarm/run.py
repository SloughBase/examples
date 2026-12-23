import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab import main


def swarm(lab):
    roles = {"clock": 1, "solar": .05, "register": .05, "settlement": .05}
    branches = lab.children(roles)
    proposals = lab.parallel([(b, k, roles[k]) for b, k in zip(branches, roles)])
    candidates = set().union(*proposals)
    # Conservative second pass. No verifier feedback is available here.
    floors = {"clock": 1, "solar": .15, "register": .1, "settlement": .1}
    accepted = {i for i in candidates
                if lab.original[i]["strength"] >= floors[lab.original[i]["kind"]]}
    lab.submit("flagged_rows.csv", accepted)
    return dict(proposed=len(candidates), rejected=sorted(candidates - accepted),
                accepted=len(accepted), fixture_f1=lab.score(accepted))


if __name__ == "__main__":
    main(swarm)
