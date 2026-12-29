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

Start a dedicated server. Use a disposable instance because the examples write to main and fork the whole database. The ports stay on this machine.

```sh
cd "$(mktemp -d)"
openssl rand -hex 16 > slough-password
chmod 644 slough-password
docker run -d --pull always --name slough-examples \
  -p 127.0.0.1:5433:5433 -p 127.0.0.1:8080:8080 \
  -e SLOUGH__SERVER__HTTP_BEHIND_PROXY=true \
  -v "$PWD/slough-password:/run/secrets/slough-password:ro" \
  ghcr.io/sloughbase/sloughbase:latest
until curl -fs http://127.0.0.1:8080/ready; do sleep 1; done
```

The examples call `slough`, SloughBase's command line. The container has it, so in the same directory make a command that runs it there.

```sh
mkdir bin
cat > bin/slough <<'EOF'
#!/bin/sh
exec docker exec -e SLOUGH_TOKEN -e SLOUGH_HOST=127.0.0.1:8080 slough-examples slough "$@"
EOF
chmod +x bin/slough
export PATH="$PWD/bin:$PATH"
```

Give your shell the credentials, which the examples pass on to `psql` and `slough`. The token lasts a day.

```sh
export PGUSER=slough PGPASSWORD="$(cat slough-password)"
export SLOUGH_TOKEN="$(slough token create examples --ttl-s 86400 \
  --user slough --user-password-file /run/secrets/slough-password)"
```

In the same shell, at the root of this repository, run

```sh
python3 terminal-bench/science-swarm/run.py --out terminal-bench/runs/first
cat terminal-bench/runs/first/flagged_rows.csv
```

Expect six accepted fixture records. Use a new output directory for each run. When finished, remove the server and its data with `docker rm --force --volumes slough-examples`.

Keep the container's port 8080 published as 8080: the command inside the container reaches the server there. With a `slough` that contains the server, built from source, `slough server` in an empty directory does instead of the container. It listens on this machine only and asks for no credentials.

See the [benchmark guide](terminal-bench/README.md) for live data, custom agents, branch inspection, and tests. New benchmark examples should live in a sibling directory with their own setup guide and runnable entry points.
