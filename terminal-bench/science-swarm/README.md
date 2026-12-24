# Science swarm

Start a [local server](../../README.md). From this directory run

```sh
python3 run.py --out ../runs/swarm
cat ../runs/swarm/flagged_rows.csv
```

Four specialists inspect duplicate clock slots, nighttime solar output, negative register values, and settlement discrepancies. A fifth branch checks the same solar rows at a stricter threshold (0.15 versus 0.05). Compare the solar and solar_review entries in `comparison.json`. The two workers disagree on fixture candidate 10, so the coordinator excludes it. Each worker has an independent branch and receives only its category of candidates through the policy interface. The coordinator applies stricter per-category thresholds, deduplicates source records and writes one CSV. The fixture proposes eight candidates and rejects IDs 10 and 11.

Use `--download` for the public dataset or follow the [shared guide](../README.md) to attach an agent. The default workers are deterministic Python policies.

## Optional Harbor run

Use Docker, uv and a checkout of terminal-bench-science at commit `ce99a909defe2dc73381507efcd7984e0909fd41`. Set SCIENCE to the checkout root.

```sh
TASK="$SCIENCE/tasks/engineering-sciences/electrical-engineering/smart-meter-audit"
PYTHONPATH="$PWD" uv run --python 3.12 --with harbor==0.31.0 harbor run \
  --path "$TASK" --agent meter_agent:MeterSwarm --env docker
```

The host adapter retrieves /app/data and uploads /app/output/flagged_rows.csv. It saves meter.log and the run summaries in the agent logs. Set METER_AGENT to an absolute trusted launcher path, and METER_PG_PORT and METER_HTTP_PORT for custom ports. This experiment uses host compute. Record that cost separately when comparing runs. The adapter has been tested with simulated file transfers. Official verifier performance is unknown.
