# One sky, three independent analyses

The [variable-star-vetting task](https://github.com/harbor-framework/terminal-bench-science/tree/v0.1.0/tasks/physical-sciences/astronomy/variable-star-vetting) asks for a class and physical period for 100 stars. What happens when different analyses of the same star disagree?

## Try it locally

Put `slough` (tested with a local pre-release build), `psql` and `uv` on PATH. Use a **dedicated, disposable local server**. Every run adds a table on main and forks the entire database. The default local setup assumes trusted clients. In one terminal run

```sh
cd "$(mktemp -d)"
slough server
```

In another terminal, from this example directory, run

```sh
uv run swarm.py --out trial-01
head trial-01/comparison.csv
awk -F, 'NR == 1 || $9+0 == 1' trial-01/comparison.csv
```

The script downloads only the 100 public input files at the pinned v0.1.0 revision. To reuse local inputs add `--data /path/to/environment/data`. Choose a fresh output directory each time. For nondefault loopback ports pass `--port 25433 --http 28080` with your actual port numbers.

1. Load one row per star with its observations and empty predictions. Create a single fork point and three named children.
2. Each worker reads its own branch and writes all predictions in one transaction. The built-in workers run Lomb–Scargle period searches using combined, red or green observations, falling back to combined data for sparse bands. Class labels are illustrative heuristics with limited coverage.
3. Run the printed cross-branch SQL join from main. Check all 100 IDs and verify the prediction columns on main stayed empty.
4. Pick the candidate with the most support per star. The built-in red and green workers fall back to combined data below 30 observations. The red_fallback and green_fallback columns record these copies, which cannot vote or win. External launchers provide their own predictions and are treated as separate votes. Support includes the eligible candidate itself and candidates with matching class and period within 2% relative to the larger period. Ties favor combined, then red, then green. Inspect support 1 first. Agreement does not establish accuracy.

`output.csv` is the submission. `comparison.csv` records all votes and the chosen worker. Reuse the printed SQL in psql to investigate individual targets. The branches remain available until you retire the disposable database. Stop the server with Ctrl-C when finished.

## Bring your own agents

```sh
uv run swarm.py --agent /absolute/path/to/launcher --out trial-02
```

The trusted launcher runs three times concurrently with one positional argument (`combined`, `red`, or `green`). Each invocation gets its own working directory with `data/target_1.csv` through `data/target_100.csv` reconstructed from its branch. Dispatch your agent with the public task instructions, map the input and output paths, and return a local `output.csv` with the exact upstream header and all 100 targets. Exit zero on success. The coordinator validates results before writing them to the respective branches. A failed worker stops submission.

Launchers run on the host and inherit its environment. Use a trusted wrapper that isolates untrusted agents in separate sandboxes, limits their resources and passes only required credentials. Separate directories and branch selection alone provide no security boundary. This file interface copies inputs per launcher. SQL branching shares stored state, not filesystem or process state.

## Optional Harbor trial

With Docker running and the upstream v0.1.0 task checked out locally, run from this directory

```sh
TASK=/path/to/terminal-bench-science/tasks/physical-sciences/astronomy/variable-star-vetting
PYTHONPATH="$PWD" uv run --python 3.12 --with harbor==0.31.0 harbor run \
  --path "$TASK" --agent star_agent:StarSwarm --env docker
```

Set `STARS_AGENT` to an absolute trusted launcher path for custom workers. The adapter also accepts `STARS_PG_PORT` and `STARS_HTTP_PORT`. It downloads only /root/data from the task environment and uploads one /root/results/output.csv. Harbor retains responsibility for grading. See swarm.log and comparison.csv in the agent logs.

This is a task-specific host-side experiment. Account for all external compute, tokens and wall time. Check competition rules before comparing to leaderboard entries. The adapter was exercised with Harbor 0.31.0 and a simulated file transfer environment. The official Docker verifier and live LLMs have not been tested.
