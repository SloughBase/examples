# Terminal-Bench Science with SloughBase

Follow the [server setup](../README.md#first-run) first. Run the commands below from this directory, in the shell with the credentials. Each example can run independently.

```sh
python3 science-swarm/run.py --out runs/team
python3 rl-rollouts/run.py --out runs/group --count 32
python3 checkpoint-replay/run.py --out runs/replay
```

- [Science swarm](science-swarm/README.md) produces one CSV from complementary roles.
- [RL rollouts](rl-rollouts/README.md) sweeps 32 thresholds and computes centered fixture rewards.
- [Checkpoint replay](checkpoint-replay/README.md) creates new children after a failed investigation.
- [Variable star](variable-star/README.md) is a separate astronomy tutorial using the v0.1.0 release and its own CLI.

## What gets forked

The three meter examples use [smart-meter-audit](https://github.com/harbor-framework/terminal-bench-science/tree/ce99a909defe2dc73381507efcd7984e0909fd41/tasks/engineering-sciences/electrical-engineering/smart-meter-audit) at a pinned revision newer than v0.1.0. By default they use 12 synthetic candidates with fixed labels. Fixture F1 measures agreement with these labels only.

[Meter preprocessing](meter.py) reads the public inputs once per run. It uses the customer list and peak event calendar, streams interval readings into household-day summaries, and checks recorded event consumption against interval totals. It treats timestamps as interval ends and handles two documented source-wide exceptions. Only candidate evidence goes into SloughBase. The full raw extract remains in files. The four simple detectors cover a subset of faults and can miss valid answers.

[The shared runner](lab.py) creates a unique table on main and one fork point. Workers read the inherited rows and update their own flags. A cross-branch query checks the results against every worker's reported decisions. The runner verifies that the final parent rows match the checkpoint. Replay temporarily changes a parent flag to distinguish the checkpoint from current main.

## Public inputs

The upstream meter task credits Smart Grid, Smart City under [CC BY 3.0 AU](https://creativecommons.org/licenses/by/3.0/au/), and the star task credits the Zwicky Transient Facility (ZTF). The repository’s Apache license does not cover these datasets.

```sh
python3 science-swarm/run.py --download --out runs/public
python3 checkpoint-replay/run.py --data runs/public/data --out runs/reuse
```

The download is about 94 MB. Supply a local task's `environment/data` directory with `--data` to skip it. Public runs leave rewards null. The separate Harbor verifier determines success. Keep benchmark data out of training corpora.

## Inspect and clean up

Pass `--port` and `--http` for nondefault local ports. Use `--workers` to limit parallel execution (default 4, maximum 8). The default cleanup discards the cohort, retaining the parent table. To inspect branches before cleanup use

```sh
python3 science-swarm/run.py --keep --out runs/inspect
psql postgresql://127.0.0.1:5433/slough -f runs/inspect/compare.sql
cat runs/inspect/checkpoint.json
slough fork discard-cohort "$(python3 -c 'import json; print(json.load(open("runs/inspect/checkpoint.json"))["fork_point"])')"
```

The checkpoint file contains the table and fork point ID. The comparison file maps branches to internal candidate IDs. Submission CSVs use original source row IDs. Retire the dedicated database after testing to remove parent tables.

## Plug in a decision policy

Pass `--agent /absolute/path/to/executable` to any meter example. The runner calls the trusted launcher once per policy in a fresh working directory. Read one JSON object from stdin with branch name, role, threshold, and candidates keyed by internal ID. Each record has kind, row, customer, strength and flag. Print a JSON list of selected integer IDs to stdout. Send logs to stderr. For example, this executable reproduces the default threshold rule.

```python
#!/usr/bin/env python3
import json
import sys

job = json.load(sys.stdin)
print(json.dumps([int(i) for i, row in job["candidates"].items()
                  if row["strength"] >= job["threshold"]]))
```

Only the runner issues SQL. Launchers inherit the host environment and can access the local server. Use a trusted wrapper to isolate any external agents and enforce resource limits. Independent branch selection provides logical isolation for cooperating workers. It does not sandbox arbitrary code.

## Integration tests

With a disposable server running, execute `python3 test_examples.py`. Set `METER_PG_PORT` and `METER_HTTP_PORT` for custom test ports. These checks use the fixture without Docker, Harbor, or a model.
