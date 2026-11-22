# Weekly Report — 2026/11/23 (11/16–11/23) — Index Selection

**Role:** Index Infra (index selection). **Times:** UTC. **Status on 11-22 (checked 09:07, read-only):** the 64M list (run 3, data cutoff 10-11) is still live. The `refresh` service runs on Host2 since 11-18. Its 11-16 cycle ended `skipped_late`, and the next cycle starts 11-29 02:15 for G = 12-01. On 11-21, batch 22 (11-16) was empty and the TA's OpenSearch node held no index.

## 1. TL;DR

1. **Rank coverage can now be filled in without an operator. Today it is 0 in every metricdb row.** #48 builds the text index from the list that was live on golden day G. At G+3 it writes `is_ranked`, `ranked_num` and `ranked_rate`. #47 stops a Metric re-run from erasing them. Both PRs are open.
2. **A fresh list would have raised batch 21's indexed rate by 3.46 pt (head) and 1.88 pt (random).** I rebuilt the list that the G = 11-01 cycle should have made. By the official rule it gives 23.08 % / 18.82 %, against 19.62 % / 16.94 % for run 3. #44 merged on 11-18 and makes this swap automatic from the 11-29 cycle.
3. **I found two blockers for 12-01, fixed one in code, and closed one dead end.** A placeholder SerpApi key emptied batch 22. #51 gives the cron jobs the real key, but 12-01 is safe only after a redeploy before 12-01 12:00. No search index is served yet. Anchor text does not help: the best weight adds +0.13 pt, and its 95 % CI crosses 0.

## 2. Impact

| Area | Before this week | After this week | Why it matters |
|---|---|---|---|
| Upstream delivery | #44 in review (changes requested 11-16) | **#44 merged 11-18 and running on Host2.** #47–#51 open | The list refresh is live. The rank, text-index and SerpApi fixes wait for review |
| Batch 21 indexed rate under a refreshed list (offline, official rule) | run 3: 19.62 % / 16.94 % | as-of list: **23.08 % / 18.82 %**. Upper bound 24.64 % / 19.91 % | It measures what the refresh is worth, before its first real cycle |
| Text index Recall@10 (Host2 trial, #49 + #50) | b20 0.0800, b21 0.0664 | b20 **0.0916**, b21 **0.0783** | +177 ranked pairs on b20. This is the first gain in the rank number |
| Rank coverage in metricdb | `ranked_num = 0`, written as a constant | A G+3 job with 20 tests. A read-only probe on real metricdb accepts b20 | Rank is the one number the Metric never measured |

"Head / random" is the two golden tags. "Rank" means a golden URL in its keyword's top 10 on our index.

## 3. Context: what this week had to answer

- **Situation:** on 11-15, #44 was in review, and the text index changes were on four local branches. Batch 22 was due on 11-16.
- **Complication:** batch 22 came back with 0 queries. The 11-16 refresh cycle could not run, because #44 merged on 11-18. Rank coverage had no code path at all.
- **Questions:**
  1. What must work so that 12-01 produces index and rank coverage without an operator?
  2. How much does a fresh list give, before the first real cycle?
  3. Does crawlerdb's anchor text help ranking?

**Last week's plan and what happened:**

| Item from W46 | Result | Note |
|---|---|---|
| Record the recrawl at its 11-16 deadline | Deferred | Not measured. The read-only aggregate moves to next week (TBD) |
| Check batch 22 for goto links, then read it once | Changed | Batch 22 has 0 queries, so there is nothing to read (§8) |
| Rebuild with the four branches, measure, open one PR | Done, changed | Measured on b20 and b21, because b22 is empty. Opened as two stacked PRs, #49 and #50 |
| Commit the `temp_file_limit` fix, run the Host2 preflight | Done | Fix `6d4024e`. #44 merged 11-18, and the TA deployed it. Issue #45 holds its follow-ups |
| Open the four #43 follow-up issues | Deferred | Rank coverage for 12-01 took the time |
| Push `fix/waf-bot-identity`, open a WebCrawler PR | Deferred | Same reason. The branch is still local |
| Ask: merge #39 before batch 22 | Done | Merged 11-15. Batch 22 failed for another reason |

## 4. What changed and why

### 4.1 Rank coverage: a job that fills in the number that was always 0 (architecture change)

- **Problem:** `CrawlerAllMetricMeasure` writes `ranked_num = 0` on every insert and every re-run. `TypesenseRankMeasure` returns at once. Of 30,336 `metric_url` rows in b20 and b21, 0 have `is_ranked`.
- **Change:**
  - #48: `isel rank --loop` runs as a compose service. At G+3 00:15 it pulls crawlerdb text, builds the index from G's live list, searches each golden keyword, and counts golden URLs in the top 10.
  - #48 writes one transaction as a new role `isel_rank`. It only updates `is_ranked` and the rank fields of G's six coverage rows.
  - #47: a new coverage row starts with NULL rank, and a re-run leaves the rank alone.
- **Why:** the index build takes 4.3 h. It cannot finish between the 11:00 swap and the 12:00 measurement. Also, the read guard blocks crawlerdb until 20:00 on G.
- **Result:** 523 unit tests pass. Review found four faults, and I fixed them (§6). A probe on Host2 accepts b20. It refuses b21, because the 11-12 re-measure rewrote its rows. Not deployed.

### 4.2 Unattended refresh: merged, deployed, first cycle on 11-29 (process change)

- **Problem:** the review of #44 found two faults. The gates rejected a list that shared under 30 % of doc_ids with the live one. Also, a step that died left its pool workers running.
- **Change:** I removed the gates. A cycle now checks only that each step did its job. Each step's process group ends from one `finally`, on every return. Model quality moves to issue #45.
- **Why:** a valid model may replace much of the list. The as-of rebuild (§4.3) replaced 38.5 %. When the OOM killer ends `select-full`, its workers keep running beside the retry.
- **Result:** approved and merged on 11-18 with 474 unit and 19 integration tests. The 11-16 cycle ended `skipped_late`, because the service started after `clear_by`. The first full cycle runs 11-29 02:15 → swap by 12-01 11:00.

### 4.3 As-of rebuild: what the G = 11-01 list would have scored (measurement)

- **Problem:** run 3 uses data from 10-11. Batch 21 showed that only 61 % of its crawled golden URLs were on the list. No one had measured what a refresh gives.
- **Change:** I exported crawlerdb on 11-19 and kept only rows fetched before 10-30 02:15, the G = 11-01 cycle start. Then I trained without b21, scored, and selected 64M. Batch 21 was scored by the official lookup rule.
- **Why:** this replays the cycle that #44 would have run, with the real pipeline and no b21 labels in training.
- **Result:**
  - Head 1,411 → 1,660 and random 1,343 → 1,492 indexed golden URLs.
  - 84 % of the head gain (343 of 408) are pages crawled after 10-11. So the list must follow the crawl.
  - The two lists share 61.5 % of URLs. 71.8 % of the new-only URLs were already in the 10-11 export, so most of the change is reordering.
  - 61.5 % is about 18 times a random draw. Each list takes 64M of a 1.66 B or 1.85 B-row pool (3.5 %), so two random lists would share 3.5 % (§7).
  - The export ran in about 7 h and survived two dropped connections.

### 4.4 Text index for listed docs without text, and the anchor test (architecture change)

- **Problem:** about 8.8M listed docs had no document in the index. 453,326 docs carried one shared "Client Challenge" page.
- **Change:**
  - #49: each listed doc without text gets a URL-only document. A challenge page counts as no text.
  - #50: `url_words` (the decoded URL) and crawlerdb's title and anchor. This week I made the crawlerdb pull locked, bounded to 150 min and incremental. The rank job runs it before each build.
- **Why:** these docs can still reach a top 10 through URL words and list rank. A pull without a lock could leave the build with no dataset.
- **Result:** b20 Recall@10 rose from 0.0800 to 0.0916, and H/F fell from 0.4348 to 0.3978 (§7). The anchor field adds 1 pair at weight 1. I recommend removing it from #50 (§6).

### 4.5 Metric cron: the real SerpApi key, and no empty batch (process change)

- **Problem:** batch 22 (11-16) has 0 queries. The Dockerfile wrote a placeholder key into `/etc/environment` at build time, and cron jobs read only that file. The real key reached PID 1 only. The code then saved the batch with `Count: 0`.
- **Change (#51):** supercronic (a cron that keeps the container's environment) replaces cron. The key comes from `metric.env`, a file outside git. `measure.py --create` checks the key and the quota first. A failed fetch now saves no batch, and the 14-day reuse skips empty batches.
- **Why:** 12-01 would come out empty, with no Disc, Crawl, Index or Rank. Writing the key into a file at start would keep the secret in the container's file system.
- **Result:** 65 tests pass (15 new). In the built image a job sees the `-e` key, and a fake key exits 1 with 0 rows in `metric_batches`. The branch includes #46. Not deployed.

## 5. Architecture and process changes

**Metric cron (#51):**

```text
Before  docker run -e SERPAPI_KEY → PID 1 only;  cron job → /etc/environment → placeholder
        every geo fails → batch saved with 0 queries → reused for 14 days
After   + supercronic: each job keeps the container env (key from metric.env)
        + check key and quota (free) → bad key: exit 1, no batch
        + a failed geo stops the run; reuse only a non-empty batch
```


**Coverage per golden day.** Steps marked `+` are new and not deployed:

```text
Before
  G 12:00 / 18:00  Metric cron: SerpApi → batch → Disc/Crawl/Index from selectdb
                   ranked_num = 0, ranked_rate = 0.0 (constant); a re-run overwrites
  text index       manual text-index-build; the TA's node :9200 is empty
After (#47, #48, #49, #50)
  G-2 02:15 → G 11:00  refresh (#44, live): export → train → score → select → swap
  G 12:00 / 18:00  Metric cron as before
                   + a new row starts with rank NULL; a re-run keeps the rank   (#47)
  + G+3 00:15      isel rank, every 600 s                                         (#48)
      + pull crawlerdb text, incremental, ≤ 150 min                              (#50)
      + build from G's live list: text docs + URL-only docs + challenge docs     (#49)
      + refuse if the batch, live run or coverage rows moved > 1 % since G
      + search each keyword, top 10, ≤ 2 per host
      + one transaction as isel_rank: is_ranked + 6 rows' ranked_num / ranked_rate
```

## 6. Key decisions

| Decision | Why | Trade-off |
|---|---|---|
| An isel job writes rank at G+3. Metric does not call a search API | No Host1 → Host2 port to open. The ranking code stays in one place. A 4.3 h build cannot fit before 12:00 | Rank shows up 3 days late. isel needs a metricdb writer role. A backfill uses today's list |
| The rank job refuses a batch whose rows moved > 1 % since G | Rank must describe the same measurement as Disc/Crawl/Index | b21 gets no rank. The 1 % drift allowance covers the 18:00 head re-fetch (b20: 5 of 4,098 URLs) |
| supercronic replaces cron in the Metric image (#51) | Jobs keep the container env, so no secret goes into a file. A bad crontab fails the build | Logs move to `docker logs metric`. If the 12:00 random fetch fails, that round has no random set |
| Refresh checks the workflow only; model quality moves to #45 | The TA asked for it in review. A valid model may replace most of the list | A worse model can go live. Evaluation stays manual |
| The as-of rebuild drops rows fetched after 10-30 | It is the only way to replay G = 11-01 without a 10-30 export | crawlerdb keeps only the latest fetch time, so refetched golden URLs drop out. The result is a lower bound |
| No anchor weight above 1, and no anchor on docs with text | +0.13 pt is noise. Weight 3 loses 2.53 pt. The upper bound for all docs is 0.28 pt | Name and brand queries lose a possible gain. That needs all inlinks per URL from the crawler (about 5 days) |

## 7. Evidence

**Batch 21 indexed rate, run 3 vs the as-of list** (official lookup URLs from the Metric container; Host2 `~/isel/asof-1101/logs/coverage-asof.json`, `compare/compare.json`).

| Tag | Golden | run 3 (cutoff 10-11) | as-of (cutoff 10-30) | Upper bound |
|---|---|---|---|---|
| head | 7,193 | 1,411 (19.62 %) | 1,660 (23.08 %) | 1,772 (24.64 %) |
| random | 7,926 | 1,343 (16.94 %) | 1,492 (18.82 %) | 1,578 (19.91 %) |

The upper bound adds the golden URLs that were crawled before 10-11 but that the as-of rule dropped, because the crawler fetched them again after batch 21 was created: 106 + 6 (head) and 84 + 2 (random). It assumes that all of them get selected. It leaves out 603 head and 683 random golden URLs whose first fetch time is unknown. Of the URLs that left the list, 85.7 % fell below the new model's threshold, and 1.3 % were dropped by the as-of rule.

**Text index trial on Host2, 11-15** (63,999,416 docs, 10,326,671 with crawlerdb text; 4.3 h, 48.2 GB; same query as the 11-07 index).

| Batch | Presence | H/F | Recall@10 | Ranked pairs |
|---|---|---|---|---|
| 20 | 0.1841 → 0.2302 | 0.4348 → 0.3978 | 0.0800 → 0.0916 | 1,227 → 1,404 |
| 21, without goto | 0.1738 → 0.2239 | 0.3819 → 0.3496 | 0.0664 → 0.0783 | 396 → 467 |

On b20, 118 of the 177 new pairs are pages fetched after 11-07, which any rebuild gets. "Presence" is the golden pairs in the index. "H/F" is the share of present pairs in the top 10.

**Anchor weight, 11-22** (same index, b20 + b21, 30,336 pairs, keywords split into dev and test before the run): weights 0.5 / 1 / 2 / 3 give 2,236 / 2,237 / 2,306 / 1,501 hits, against 2,236 without anchor. Dev picks 2; test gives +0.13 pt, 95 % CI [−0.03, +0.29]. crawlerdb keeps only one anchor per URL, and 91 % of links are same-site.

**Why two lists share 61.5 % while two golden batches share 1.6 %** (feature gain shares from both LightGBM models on Host2; overlaps from `compare/granularity.json`):

- Both models use the same 45 features. Three groups carry about 94 % of the gain (new / old model):
  - link counts (`rel_ext`, `rel_inlinks`, `log_inlinks`, `log_ext`): 35.6 % / 31.7 %;
  - the golden history of the host and path (`lift_hp`, `dem_host` and others): 30.6 % / 25.8 %;
  - the URL's own golden history (`hist_decayed`): 27.8 % / 36.7 %. It applies only to about 20k past golden URLs (21,113 positives), so it cannot pick most of 64M.
- So the 64M come mostly from link counts and host history. Both change little in 19 days.
- Golden keywords change every batch (6–9 of 1,000 repeat), so golden URLs repeat only 1.3 % (head) and 0.6 % (random). At the host level, golden overlaps 59.0 % / 52.4 %, and the two lists overlap 72.2 %.
- The lists differ from golden at the URL level. Inside a host, the model keeps the same well-linked pages, but each batch's queries pick other pages. On YouTube the new list holds 413,818 URLs and catches 63 of 1,344 b21 golden URLs.
- The new model gives `log_inlinks` 9.0 % (old 1.4 %) and `dem_host` 8.3 % (old 4.3 %). These shifts and 19 more days of crawl explain the 38.5 % that changed.

## 8. Problems found, risks and asks

| Problem or risk | Impact | Ask | Owner |
|---|---|---|---|
| The Metric image has a placeholder `SERPAPI_KEY` in `/etc/environment`, and cron reads it. Batch 22 got `Invalid API key` and 0 queries | 12-01 gets no batch, so no Disc, Crawl, Index or Rank | Review #51 and redeploy `metric` before 12-01 12:00, not at minute :00. Copy the key from the running container into `metric.env` | TA |
| A trial batch made after 11-17 is reused by the 12-01 cron (14-day reuse). #51 skips only empty batches | 12-01 data lands in the wrong batch | Create no trial batch until 12-01. Check the key with `getQuota.py`, not `measure.py --create` | TA, Metric team |
| The rank job needs #47, a metricdb role and an approval before 12-04 | No rank for 12-01 | Review #47 → #48. Create `isel_rank` with the column grants in #48 | TA |
| The new list's ~24.6M new URLs have no text at swap, and only ~1.5 days remain before 12-01 | Indexed rises, but rank stays capped | Review #49 so these docs get URL-only documents | TA |
| Host2 OOM on 11-16/17. OpenSearch 64g, the build 24g and WebCrawler #154 (128 GiB) meet the 11-29 export | The cycle or the build fails | Hold #154 until after 12-01, or cap it | Crawler team, TA |
| `migrate.py` holds a database password in the repo | The credential is exposed | Rotate it and read it from the environment | TA |

## 9. Next week

1. Get #51 reviewed and deployed before 12-01 12:00. After the redeploy, check the key with `Metric/getQuota.py` (needs TA).
2. Get #47 and #48 merged. Run `isel rank --dry-run` on Host2 once the role exists (needs approval).
3. Remove `anchor` from #50. Get #49 merged, then rebase #50 onto `main`.
4. Watch the 11-29 02:15 cycle: step times, swap by 12-01 11:00, `recrawl-sync`. Record them in #45.
5. Record recrawl progress (fetched, real text) with one read-only aggregate. Push `fix/waf-bot-identity` if time allows.

## 10. Links

| What | Where |
|---|---|
| Upstream PRs | NTU-CSIE5376/WebSearchEngine #44 (merged 11-18); #47, #48, #49, #51 (open), #50 (draft) |
| Issues | WebSearchEngine #45 (first refresh cycle, model quality) |
| Investigation | `docs/issues/2026-11-21-coverage-automation-gaps.md` |
| Experiment records | Host2 `~/isel/asof-1101/compare/`; `~/isel/work/text_index/anchor_exp1/live/result.json`, `anchor_probe/result.json` |
| Write-ups | [Anchor text and the index](https://claude.ai/artifact/ULnwKJEA7khg2aXdFJYZ22); [64M list: as-of 10-30 vs run 3](https://claude.ai/artifact/MXgMTUvw75WhSpLsChbLAN) |
| Design and runbook | WSE `IndexSelectionV2/docs/DESIGN.md` §11, `TEXT_INDEX.md` ("The rank job") |
| Live list | selectdb `:5445`, run 3 `20261102T091240977675Z`, cutoff 10-11 09:19 |
| Commits | WSE `ccf74ef` … `484fcdd` (24, plus the #44 squash `4e8020a`); `metric/keep-rank-fields` `22cfd75`; `metric/serpapi-key-supercronic` `1c14a89` (#51) |
