# RL rollouts with a threshold sweep

Start a [local server](../../README.md). From this directory run

```sh
python3 run.py --count 32 --workers 4 --out ../runs/batch
head -20 ../runs/batch/rollouts.json
```

One Fork N request creates the whole cohort. Each worker tries one threshold on all candidates. Thresholds range from 0.01 to 0.81, making this a deterministic threshold sweep. On the 12-row fixture, 32 thresholds yield seven distinct selections. Each branch produces a separate CSV. The default four workers limit simultaneous connections even when 32 branches exist.

Once every rollout succeeds, the runner computes fixture F1 and subtracts the group mean from each reward. Inspect `rollouts.json` for the threshold, reward and centered reward. No model weights are updated. An incomplete group fails the run.

Replace the policies with [your own launcher](../README.md). Public inputs produce unscored artifacts for separate evaluation. Use training data you control for any policy updates.
