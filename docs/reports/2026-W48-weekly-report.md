# Weekly Report — 2026/11/30 (11/23–11/30) — Index Selection

**Role:** Index Infra (index selection). **Times:** UTC. **Status on 11-29 (checked 12:12, read-only):** the 64M list (run 3, data cutoff 10-11) is still live. Host1 runs the course Metric image since 11-28. Host2 runs the rank service since 11-29 05:31. The 12-01 refresh cycle is scoring shard 32 of 256. No coverage row has a rank yet.

## 1. TL;DR

1. **The December rank path is merged and deployed. The first rankCov lands on 12-01 after 16:00.** Eight PRs merged this week. The TA started the rank service with the December overlay, the `isel_rank` role and a pinned-index design.
2. **Listing uncrawled URLs would raise indexCov by 6.37 pt (b20) and 4.04 pt (b21), but rankCov stays the same.** This is an offline backtest with no look-ahead. 87–98 % of the extra hits are URLs that the crawler already tried and failed. I ask the TA and the professor if such URLs count, before I ship it.
3. **Once the schedule returns to the 1st and 16th, every golden day would lose its rank. #60–#62 fix this, and #58/#59 close the 12-01 timing risk.** The 18:00 head job rewrites random's URLs (b20: 1,849 in the row, 1,852 in the rows), and a G-2 start leaves the new list 12.6 % text at the build instead of 60.7 %. §5 shows the automated timeline after these five open PRs merge.

## 2. Impact

| Area | Before this week | After this week | Why it matters |
|---|---|---|---|
| Upstream delivery | #44 merged. #47–#51 open | **8 merged:** WSE #47–#51, #56, #57 and WebCrawler #167. **5 open:** #58–#62 | The whole December path is on `main`. #60–#62 cover the normal months |
| Rank coverage | No service. `ranked_num = 0` in every row | Rank service live on Host2 with the December overlay and the `isel_rank` role. First write: 12-01 ≥ 16:00 | Rank is the one number the Metric never filled in |
| Metric for December | Placeholder key. Batch 22 had 0 queries. The schedule was lost on a container swap | Course image since 11-28: Dec 1/8/15 crontab, phase state on the host, one coverage measure per batch | 12-01 gets Disc, Crawl and Index without an operator |
| URL key agreement | 11 of 165,625 golden URLs got another key in Metric. 5 rows tolerated | All three services pin w3lib 2.5.0 and test 14 shared key vectors. 0 rows tolerated | One respelled URL would refuse a whole golden day |
| indexCov with uncrawled URLs (offline, Q = 16M) | crawled only: 22.9 % / 20.9 % | **29.3 % / 24.9 %** (b20 / b21) | This is the largest indexCov gain that I have measured so far. It needs the TA's acceptance |

"Q = 16M" means that the last 16M of 64M slots go to the top uncrawled URLs.

## 3. Context: what this week had to answer

- **Situation:** on 11-22, #47–#51 were open, and every rank field was 0. The first unattended refresh cycle was due on 11-29.
- **Complication:** the course moved golden days to 12-01, 12-08 (head only) and 12-15. Each of these days has a guard window from 00:00 to 16:00. The TA found two correctness faults in #48. Also, Metric and the crawler used different w3lib versions.
- **Questions:**
  1. What must be merged and deployed so that 12-01 gets all four coverage numbers without an operator?
  2. Can the list gain from URLs that the crawler has discovered but not fetched?
  3. What breaks when the schedule returns to the 1st and 16th after December?

**Last week's plan and what happened:**

| Item from W47 | Result | Note |
|---|---|---|
| Deploy #51 before 12-01 12:00, then check the quota | Done | Merged 11-27, deployed 11-28 (`metric:course-499e284-20261128`). The quota check after redeploy is TBD |
| Merge #47 and #48, then dry-run once the role exists | Done | Merged 11-23 and 11-27. The role exists, and the TA started the live service on 11-29 |
| Remove anchor from #50, merge #49, rebase #50 | Changed | #49 merged 11-26. #50 merged 11-27 with anchor at weight 1. At weight 1 it changes 1 of 2,237 hits (W47) |
| Watch the 11-29 02:15 cycle and record it in #45 | In progress | Export, sample and model are done (§7). The #45 record is due next week |
| Record recrawl progress. Push the WAF branch | Done / deferred | 11-24: 55.68M fetched, 6.33M failed, 0.99M gone (88 % fetched). The branch is still local |
| Asks: hold WebCrawler #154, create no trial batch | Changed | #154 merged 11-23 anyway. The 11-29 export still finished with 0 failed shards, and Host2 had 558 GB of memory available. The newest batch is still 21 |

## 4. What changed and why

### 4.1 Rank coverage on the golden day itself (architecture change)

- **Problem:** W47's design ranked at G+3. The TA showed that the check compared only `total` and `indexed_num`, so swapped golden URLs could pass. December batches come 7 days apart, and the guard blocks crawlerdb reads on G until 16:00.
- **Change:**
  - #48: the job builds the live list's index on G-1 (start 17:30–19:00). At 00:00 on G it pins that physical index by a file, and every rank query uses that index.
  - #48: before it ranks, every golden row must have a `shard_id`. The counts must match exactly, and each `is_indexed` must match the live list. The job saves the rows as a snapshot. At write time it locks the rows and writes nothing if they differ from the snapshot.
  - #57: from 15:00 on G-1, the job pulls crawlerdb titles and anchors for the list that is live. `_PULL.json` records which list the pull served.
- **Why:** Metric records no measurement id, so an exact snapshot is the only way to tie a rank to one measurement. A 4.3 h build cannot run inside G's guard window.
- **Result:** the TA reran 616 unit tests on #57. The service runs image `rank-c9cb5c1-20261129` with `december-2026.toml`. Today it is idle, because the newest batch (21) is from 11-01.

### 4.2 Metric for the December schedule (process change)

- **Problem:** the TA's course runner and crontab lived only inside the running container. A documented redeploy would bring back the 1st/16th schedule. The course crontab also had no coverage job, so December would get no coverage rows.
- **Change (#51):** the runner `run_golden.py` moved into the repo, and its phase state moved to `/data/metric-course` on the host. `METRIC_CRONTAB` selects `crontab.course-202612`. `measure_golden.py` measures each batch once after its last phase, until 15:50. `check-cron.sh` checks the schedule without a search.
- **Why:** a replaced container must resume the day and repeat no phase. Coverage must exist before the rank job reads it at 16:00.
- **Result:** the TA reran 78 tests and approved on 11-27. Host1 shows the course crontab in the live container. Two follow-ups are open: #53 (preflight credits) and #54 (a failed search deletes URLs).

### 4.3 One URL key for crawler, Metric and isel (architecture change)

- **Problem:** Metric used w3lib 2.4.1, and the crawler and isel used 2.5.0. 11 golden URLs got other keys, for example a `;` in the query or `%3B` in the path. The crawler pinned only `Scrapy>=2.13`, and Scrapy 2.20.0 requires w3lib 2.6.0.
- **Change:** #56 pins w3lib 2.5.0 in Metric and isel. WebCrawler #167 pins Scrapy 2.19.0 and w3lib 2.5.0, and moves the API from 2.3.1. All three run the same 14 key vectors: 2.4.1 fails 7, and 2.6.0 fails 3.
- **Why:** the next crawler image would have changed stored keys, so the same page would get a second row. The rank check is exact, so one respelled row would refuse G.
- **Result:** both PRs merged on 11-27. The rank job's 5-row tolerance is gone (`f83854e`).

### 4.4 Experiment: uncrawled URLs in the list (measurement)

- **Problem:** isel ranks only URLs that the crawler fetched at least once. 15.8–23.1 % of b20 and b21 golden URLs were never fetched, so the list can never hold them.
- **Change:** I trained a second model on uncrawled URLs and gave it the last Q slots of the 64M list. It uses only facts known before the batch time T (URL shape and the domain's golden history), and no link counts or anchors.
- **Why:** link counts grow after a URL becomes golden. My 11-25 run used today's counts, and that added 1.1–1.4 pt that would not exist live.
- **Result:** at Q = 16M, indexCov rises by +6.37 pt [5.87, 6.89] on b20 and +4.04 pt [3.61, 4.48] on b21. Rank loses at most 0.05 pt. Above 16M an uncrawled slot hits no more often than a crawled slot.
- **Limit:** 1,022 of 1,044 (b20) and 617 of 712 (b21) extra hits are URLs that the crawler tried and failed, for example on Instagram, YouTube or ESPN. The gain therefore comes from the Metric rule "listed = indexed", and the search results do not get better.

### 4.5 Normal months after December: #60, #61, #62 (process change, open)

- **Problem:** I replayed a normal golden day against the code and the data, and found three faults:
  - **Head rewrites random.** At 18:00, head deletes and re-inserts the URLs of every head keyword (`HeadQueryStrategy.py:68`). In b20, 52 keywords and 398 rows were shared with random. Random's 12:00 row says indexed 1,849, but its rows now give 1,852, so the exact check refuses G.
  - **Too little recrawl.** A G-2 start swaps about G-2 22:00, which leaves ~19 h before the G-1 17:30 build. On the 11-02 list, 12.6 % of the docs had text after 19 h, and 60.7 % after 67 h.
  - **Late swaps.** The old `swap_by` was G 11:00. A list swapped after the G-1 build has no index of G, so the job refuses G.
- **Change:**
  - #61: Metric measures random again after head, with no search.
  - #62: the rank job waits up to `rank.settle_min` (240 min) for counts that disagree, before it refuses.
  - #60: refresh starts on G-4 and must swap by G-1 14:30. A later cycle keeps the old list.
- **Why:** each fault stops a rank number or lowers it. December is a one-off, so I kept its overlay and planned one manual switch-back day instead of a date calendar in code.
- **Result:** with #58, #59, #60 and #62 merged together, ruff passes, unit tests give 628 passed, and integration tests give 73 passed. #61's Metric schedule tests give 12 passed. The windows printed from the config match the timeline in §5. Nothing is deployed yet.

## 5. Architecture and process changes: the automated timeline after #58–#62

**A normal golden day, G = 1st or 16th** (UTC; from Jan 1). `+` marks a change from #58–#62:

```text
  G-4 02:15         refresh: export crawlerdb (8.1 h) → train → score (~9 h)          + was G-2
  G-4 ~22:00        refresh: select → publish → swap → verify → recrawl-sync
                    recrawl of the new docs starts (~67 h before the build)
+ G-1 14:30         refresh: swap_by. A cycle that missed it keeps the old list      (#60)
  G-1 15:00–17:30   rank: pull crawlerdb title/anchor for the live list
+                   the pull's lookups end by 17:30, even under IO load               (#59)
  G-1 17:30         rank: build the live list's index (64M, ~4.3 h → ~21:50)
+                   a failed or stale build starts again until 23:00 (ends ~03:20)    (#58)
  G   00:00         rank: pin the index. The guard closes crawlerdb/metricdb to 20:00
  G   12:00         Metric: random, 1,000 searches, measure (reads the live list)
  G   18:00         Metric: head, 1,000 searches, measure
+                   then random again, no search: its row matches its rows           (#61)
  G   20:00–24:00   rank: wait until the counts match, then search and write         (#62)
                    ranked_num and ranked_rate into G's six coverage rows
```

Margin: the expected swap comes ~2.7 days before `swap_by`, and the build ends ~2 h before midnight with a second try left.

**Each batch in December and January** (the overlay stays on rank and refresh until the switch-back day):

| G | New list | Refresh cycle | Recrawl before the build | Index build | Metric measures | Rank writes |
|---|---|---|---|---|---|---|
| Dec 1 | yes | 11-29 02:15 (old image, G-2); swap ~11-29 22:00 | ~19 h | 11-30 17:30 | 00:05 → ~08:30 | ≥ 16:00 |
| Dec 8 | no, the Dec 1 list | — | ~7.8 days | 12-07 17:30 | head 01:00 → ~02:30 | ≥ 16:00 |
| Dec 15 | yes | 12-11 02:15 (#60); swap_by 12-14 14:30 | ~67 h | 12-14 17:30 | 00:05 → ~08:30 | ≥ 16:00 |
| Jan 1 | yes | 12-28 02:15; swap_by 12-31 14:30 | ~67 h | 12-31 17:30 | 12:00 and 18:00 (+ random again) | 20:00–24:00 |

**Deploy order** (all by the TA; dates in `DEPLOY_REMINDER_2026-12.md`):

```text
by 11-30 15:00          rank    ← #58 + #59, overlay kept; refresh untouched
12-02 … 12-11 02:15     refresh ← #60, overlay kept (the restart the Dec 15 cycle needs anyway)
one day 12-17 … 12-27   rank    ← #62, overlay off      (after Dec 15 is done, before 12-31 15:00)
                        refresh ← overlay off           (before 12-28 02:15)
                        Metric  ← #61, default crontab  (after 12-16 20:00, before 01-01 12:00)
```

## 6. Key decisions

| Decision | Why | Trade-off |
|---|---|---|
| Build on G-1 and rank on G after 16:00, not at G+3 | Rank appears on G. The guard blocks crawlerdb on G until 16:00 | One build window per list. A late failure leaves no second build until #58 merges |
| Match Metric's rows exactly, and lock them at write | Metric has no measurement id. The TA showed that equal counts can hide swapped URLs | Any re-measure of G refuses its rank |
| Pin the live crawler's w3lib 2.5.0, not 2.6.0 | crawlerdb keys are already written with 2.5.0 | Every future normalizer upgrade is a stored-key migration |
| Do not ship uncrawled URLs for 12-01 | The gain is indexCov only, and the full read is not timed | 12-01 gives up an estimated +4 to +6 pt |
| Start each cycle on G-4, not G-2 (#60) | Text at the build: 60.7 % of the list instead of 12.6 % | The crawl cutoff is 2 days older: about −0.36 / −0.20 pt indexCov, a linear estimate |
| Keep the old list when the swap misses G-1 14:30 (#60) | A list with no index of G gets its rank refused | That G misses the fresher list's indexCov |
| Measure random again after head, not reuse random's URLs in head (#61, #62) | Head keeps its meaning: 18:00 search results | Random's Disc/Crawl come from ~19:00, not 12:00 |
| Keep the December overlay and switch back by hand on one day | December is a one-off. A date calendar would touch five call sites | Three services must switch on one day, 12-17 … 12-27 |

## 7. Evidence

**Uncrawled backtest E1, 11-28** (Host2 `~/isel/exp-uncrawled-e1/summary.json`; 1/1024 crawlerdb sample, 3,044,563 rows; paired query bootstrap, 10,000 draws; b20 T = 10-11, b21 T = 10-30):

| Last Q slots uncrawled | b20 Δ indexCov | b21 Δ indexCov | Rank loss at most |
|---|---|---|---|
| 4M | +5.10 pt | +3.45 pt | 0.02 pt |
| **16M** | **+6.37 pt** | **+4.04 pt** | **0.05 pt** |
| 24M | +6.39 pt | +3.86 pt | 0.10 pt |
| Past golden, still uncrawled (no model) | +2.25 pt (17,490 slots) | +1.20 pt (12,410 slots) | 0 |

Δ = (uncrawled hits − crawled hits removed) / golden: b20 (1,044 − 66) / 15,360, b21 (712 − 102) / 15,119. The rank loss counts top-10 hits that the replaced slots held on the 11-15 index: 8 of 15,328 pairs and 3 of 5,967 pairs. When I shuffled link counts and anchors between rows, every Δ stayed the same. This test shows that the model does not use them.

## 8. Risks and asks

| Risk | Impact | Ask | Owner |
|---|---|---|---|
| Under IO load the read guard can hold a pull from 17:29 to 19:10 (the TA's test on #57) | The build misses 19:00, and 12-01 gets no rankCov | Review #59 and #58. Redeploy rank before 11-30 15:00, or else keep `rank --golden-day 2026-12-01` as the manual fallback | TA |
| The swap lands after 11-30 17:30 | The build indexes the old list, and the job refuses G | I check the swap on the morning of 11-30 | Me |
| The refresh lacks the December overlay | 12-15 gets no new list | Restart refresh with #60 and `compose.december-2026.yaml` after the 12-01 cycle, before 12-11 02:15 | TA |
| The switch-back day is missed | Jan 1 gets no batch, or its rank is refused | Review #61 and #62. Switch rank, refresh and Metric back on one day, 12-17 … 12-27 | TA |
| SerpApi credits for January. December spends up to ~4,980 | Jan 1 gets no batch | Check with `Metric/getQuota.py` on the switch-back day | TA |
| Uncrawled URLs raise indexCov without content. The professor criticized V1 for a list that was 68 % such URLs | A gain that the course may not accept | Decide yes or no on "listed but uncrawled counts as indexed" before 12-08 | Professor, TA |

## 9. Next week

1. Confirm 12-01: `pull.status = done` with `stopped = false`, the build's `crawlerdb_text_run` = the live run, and `ranked_num` written after 16:00. Record it in #45.
2. Get #58 and #59 merged before 11-30 15:00, and #60 before the refresh restart for Dec 15. The recovery steps for a `refused` G that the TA asked for on #57 are in #62.
3. Get #61 and #62 reviewed before the switch-back day. Open the partial-coverage issue.
4. Time a full read and score of the `ext ≥ 1` uncrawled pool. Lock a shadow list before 12-08 and score it when golden appears.
5. Ship uncrawled URLs for 12-15 only if the answer in §8 is yes (needs approval).

## 10. Links

| What | Where |
|---|---|
| Upstream PRs | WSE #47, #48, #49, #50, #51, #56, #57 (merged); #58, #59, #60, #61, #62 (open). WebCrawler #167 (merged). #24 and WebCrawler #107 closed |
| Deploy plan | Course dir `DEPLOY_REMINDER_2026-12.md` (deadlines and the switch-back checklist) |
| Issues | WSE #45, #52–#55; WebCrawler #166 |
| Experiment records | Host2 `~/isel/exp-uncrawled-e1/` (11-28, current); `~/isel/exp-uncrawled-b21/summary.md` (11-25, replaced) |
| Write-up | [isel candidate pools: crawled only, or also discovered](https://claude.ai/artifact/Mx5XBP5DKv8hSCEMZdrDrZ) |
| Design and runbook | WSE `IndexSelectionV2/docs/TEXT_INDEX.md` ("The rank job"), `config/december-2026.toml`; `Metric/docs/03-dockerfile-operations.md` §8 |
| Deployed | Host1 `metric:course-499e284-20261128`; Host2 `rank-c9cb5c1-20261129`, refresh `4e8020a-20261118-r3` |
| Commits | WSE `28311ec` … `4704796` (18: 7 squash merges, 11 branch commits); WebCrawler `9b4882f`, `a25e616` |
