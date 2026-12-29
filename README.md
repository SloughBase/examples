# SloughBase examples

Run small experiments with writable database branches for AI agents. These examples show how to prepare shared data, give each worker an independent SQL workspace, and compare the results from the parent.

## Repository layout

Each benchmark has its own top-level directory. Start with [Terminal-Bench](terminal-bench/README.md), which uses tasks from [Terminal-Bench Science](https://github.com/harbor-framework/terminal-bench-science).

| Example inside terminal-bench | What you can try |
| --- | --- |
| [science-swarm](terminal-bench/science-swarm/README.md) | Compare overlapping specialist decisions into one submission |
| [rl-rollouts](terminal-bench/rl-rollouts/README.md) | Sweep 32 decision thresholds from one checkpoint |
| [checkpoint-replay](terminal-bench/checkpoint-replay/README.md) | Recover an earlier database state and compare two continuations |
| [variable-star](terminal-bench/variable-star/README.md) | Compare three astronomical period searches with cross-branch SQL |

## First run

You need Docker, PostgreSQL's `psql` client and `curl`. The meter examples use Python 3.10+ and the standard library. No model credentials or dataset downloads are needed for the fixture.

Install `slough`, SloughBase's command line, on Linux or macOS. If the script says that its directory is not on your PATH, add it.

```sh
curl -fsSL https://docs.sloughbase.com/install.sh | sh
```

Start a dedicated server. Use a disposable instance because the examples write to main and fork the whole database. The ports stay on this machine.

```sh
cd "$(mktemp -d)"
openssl rand -hex 16 > slough-password
chmod 644 slough-password
docker run -d --name slough-examples \
  -p 127.0.0.1:5433:5433 -p 127.0.0.1:8080:8080 \
  -e SLOUGH__SERVER__HTTP_BEHIND_PROXY=true \
  -v "$PWD/slough-password:/run/secrets/slough-password:ro" \
  ghcr.io/sloughbase/sloughbase:1.0.0-preview.2
until curl -fs http://127.0.0.1:8080/ready; do sleep 1; done
```

In the same directory, give your shell the credentials. The examples pass them on to `psql` and `slough`. The token lasts a day.

```sh
export PGUSER=slough PGPASSWORD="$(cat slough-password)"
export SLOUGH_TOKEN="$(slough token create examples --ttl-s 86400 \
  --user slough --user-password-file slough-password)"
```

In the same shell, at the root of this repository, run

```sh
python3 terminal-bench/science-swarm/run.py --out terminal-bench/runs/first
cat terminal-bench/runs/first/flagged_rows.csv
```

Expect six accepted fixture records. Use a new output directory for each run. When finished, remove the server and its data with `docker rm --force --volumes slough-examples`.

With a `slough` that contains the server, built from source, `slough server` in an empty directory does instead of the container. It listens on this machine only and asks for no credentials.

See the [benchmark guide](terminal-bench/README.md) for live data, custom agents, branch inspection, and tests. New benchmark examples should live in a sibling directory with their own setup guide and runnable entry points.
