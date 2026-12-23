# SloughBase examples

Run small experiments with writable database branches for AI agents. These examples show how to prepare shared data, give each worker an independent SQL workspace, and compare the results from the parent.

## Repository layout

Each benchmark has its own top-level directory. Start with [Terminal-Bench](terminal-bench/README.md), which uses tasks from [Terminal-Bench Science](https://github.com/harbor-framework/terminal-bench-science).

| Example inside terminal-bench | What you can try |
| --- | --- |
| [science-swarm](terminal-bench/science-swarm/README.md) | Combine four specialist analyses into one submission |
| [rl-rollouts](terminal-bench/rl-rollouts/README.md) | Score 32 attempts independently from one checkpoint |
| [checkpoint-replay](terminal-bench/checkpoint-replay/README.md) | Recover an earlier database state and compare two continuations |
| [variable-star](terminal-bench/variable-star/README.md) | Compare three astronomical period searches with cross-branch SQL |

## First run

Install the SloughBase CLI and server from the [SloughBase project](https://github.com/SloughBase/SloughBase). Put the `slough` binary and PostgreSQL's `psql` client on PATH. The meter examples use Python 3.10+ and the standard library. No model credentials or dataset downloads are needed for the fixture.

Start a dedicated server in an empty directory. Use a disposable instance because the examples write to main and fork the whole database.

```sh
cd "$(mktemp -d)"
slough server
```

In another terminal at the repository root, run

```sh
python3 terminal-bench/science-swarm/run.py --out terminal-bench/runs/first
cat terminal-bench/runs/first/flagged_rows.csv
```

Expect six accepted fixture records. Use a new output directory for each run. Stop the server with Ctrl-C when finished. The database stays in the temporary directory until removed.

See the [benchmark guide](terminal-bench/README.md) for live data, custom agents, branch inspection, and tests. New benchmark examples should live in a sibling directory with their own setup guide and runnable entry points.
