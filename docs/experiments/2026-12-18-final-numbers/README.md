# Numbers for the final report (2026-12-18)

Both scripts are read-only. They run inside the rank container on Host2, so they use the deployed code:

```bash
docker exec -i <rank container> python - < ltr_gain.py
docker exec -i <rank container> python - < search_latency.py
```

## `ltr_gain.py`: the learned model against the formula on Dec 15

```text
head: 7152 URLs, formula 1114, LTR 1420, gain +4.28 [+3.69, +4.88] points; keywords better 286, worse 48, same 664
random: 7777 URLs, formula 1162, LTR 1431, gain +3.46 [+2.94, +3.99] points; keywords better 267, worse 46, same 686
```

The four hit counts equal the record of the rank job (`work/rank/2026-12-15.json`).

## `search_latency.py`: one keyword at a time on the live 64M index

300 random keywords of Dec 15, seed 20261218. OpenSearch has 16 CPUs and 8 shards. The client has 4 CPUs on the same host.

```text
formula, first pass              n=300 p50=68 p95=119 p99=159 max=406 ms
  top 10 equal to the official record: 300 / 300
re-ranking, no inlinks           n=300 p50=197 p95=323 p99=354 max=565 ms
  candidates                     n=300 p50=109 p95=225 p99=268 max=489 ms
  features                       n=300 p50=53 p95=72 p99=83 max=109 ms
  model                          n=300 p50=31 p95=38 p99=43 max=52 ms
formula, second pass             n=300 p50=68 p95=120 p99=162 max=402 ms
  top 10 equal to the official record: 300 / 300
  formula, 1-1 tokens            n=66 p50=43 p95=52 p99=64 max=73 ms
  formula, 2-2 tokens            n=115 p50=64 p95=89 p99=95 max=99 ms
  formula, 3-4 tokens            n=95 p50=90 p95=116 p99=135 max=145 ms
  formula, 5-999 tokens          n=24 p50=119 p95=215 p99=361 max=402 ms
```

An earlier run on the same day gave a formula p50 of 65 ms and a re-ranking p50 of 189 ms.

Not measured: network time, parallel users, and the bundle with inlinks, which reads them in bulk from an export.
