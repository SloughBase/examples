import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lab import main


def rollouts(lab):
    count = lab.args.count
    branches = lab.children([f"r{i}" for i in range(count)])
    jobs = [(b, "all", round(.01 + i * .8 / (count - 1), 6))
            for i, b in enumerate(branches)]
    results = lab.parallel(jobs)
    rewards = [lab.score(ids) for ids in results]
    mean = None if lab.real else sum(rewards) / count
    group = []
    for (b, _, threshold), ids, reward in zip(jobs, results, rewards):
        lab.submit(b + ".csv", ids)
        group.append(dict(branch=b, threshold=threshold, reward=reward,
                          centered_reward=None if lab.real else reward - mean))
    lab.save("rollouts", group)
    return dict(completed=count, mean_fixture_f1=mean)


if __name__ == "__main__":
    main(rollouts)
