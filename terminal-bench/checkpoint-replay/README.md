# Replay after a bad decision

Start a [local server](../../README.md). From this directory run

```sh
python3 run.py --out ../runs/replay
cat ../runs/replay/comparison.json
```

The environment saves a fork point after preprocessing. An intentionally faulty worker then flags every candidate. Only after verifying that write does the runner create two more children from the saved point. Each checks that it inherited the original clean rows.

| Branch suffix | Decision | Fixture flags |
| --- | --- | ---: |
| failed | Accept everything | 12 |
| strict | Strength at least 0.5 | 4 |
| sensitive | Strength at least 0.1 | 7 |

The runner checks that the failed branch still holds all 12 flags and main has none. Inspect the three CSVs to see which source records changed. Add `--keep` for [live SQL inspection](../README.md). The checkpoint covers database rows only. Replaying an external agent's full process would also require its code, files and conversation state.
