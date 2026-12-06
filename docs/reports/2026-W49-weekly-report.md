# Weekly Report — 2026/12/07 (11/30–12/07) — Index Selection

**Role:** Index Infra (index selection). **Times:** UTC. **Status on 12-06 14:56 (read-only):** the Dec 1 list (run 4, cut 11-29) is live. Batch 23 (Dec 1) has all four coverage numbers. The Dec 8 refresh cycle finished its export and is scoring (190 of 256 shards). Its swap deadline is Dec 7 15:00. Host2 runs rank and delta `4a0abbe` (#66) and refresh `d763569` (#64). The delta lane is idle until Dec 7 09:10.

## 1. TL;DR

1. **Dec 1 is the first batch that ran end to end on our pipeline. indexCov rose to 27.20 % / 28.06 % (random / head), and RankCov exists for the first time: 12.05 % / 10.72 %.** Batch 21 had 16.94 % / 19.62 % and no RankCov. Of the golden URLs that the crawler fetched, the list now holds 79 %, against 61 % before.
2. **Three studies show where the next points are.** A fresher list is worth up to +1.3 pt indexCov. Fresher page text is worth 0 (−0.05 / −0.01 pt). The ranking formula gains +0.60 / +0.44 pt RankCov with three settings, but more weight tuning gives nothing.
3. **Six PRs merged.** #63 got Dec 1 its RankCov. #64 gives Dec 8 its own list. #65 makes the G-1 title pull finish. #66 adds the G-1 delta lane, which is deployed and dry-runs on Dec 7.

## 2. Impact

| Area | Before this week | After this week | Why it matters |
|---|---|---|---|
| Official indexCov (random / head) | Batch 21: 16.94 % / 19.62 % (run 3, cut 10-11) | Batch 23: **27.20 % / 28.06 %** (run 4, cut 11-29) | +10.26 / +8.44 pt. The first list that the unattended refresh (#44) made |
| Crawled golden that is on the list | 61.4 % / 60.8 % | **79.0 % / 78.7 %** | This share is isel's own work. Crawling also rose: 27.6 → 34.4 % / 32.3 → 35.6 % |
| Official RankCov (random / head) | 0 in every row since batch 1 | **12.05 % / 10.72 %** (937 / 761 URLs) | The Metric had never filled this field. 44 % / 38 % of indexed golden reach the top 10 |
| G-1 title pull from crawlerdb | 12-01: 31.9M docs wanted, 72 % asked, then stopped at the build | 12-05 pre-pull: 11.84M wanted, 9.34M reused, 2.50M asked, complete in 27 min | Every listed doc that crawlerdb has a title for gets it in the index |
| List age on Dec 8 | 9 days (the 11-29 list) | 2 days (cycle cut 12-06 02:16) | On batch 23, pages first fetched in the last 7 days before the cut gave 3.48 pt head indexCov |
| Upstream PRs | 5 open (#58–#62) | **6 merged** (#58, #59, #63, #64, #65, #66), #60 closed, 2 open (#61, #62) | Everything Dec 8 needs, and the Dec 7 delta dry run, is on `main` and deployed (12-06 14:48) |

Head discovered and crawled counts come from Metric's rates (2,531 crawled of 7,102).

## 3. Context: what this week had to answer

- **Situation:** on 11-29 the first unattended refresh swapped in run 4. #58–#62 were open.
- **Complication:** Dec 1 got indexCov but no RankCov, and its title pull stopped at 72 %. The TA then asked for a fresh list for Dec 8 too. #60 (start on G-4) was still open.
- **Questions:**
  1. Where do the golden URLs that we miss on Dec 1 go?
  2. Should the list be re-scored often from early on, or once on G-1?
  3. Do stale page text and the ranking formula cost RankCov?

| Item from W48 | Result | Note |
|---|---|---|
| Confirm 12-01: full pull, build of the live run, RankCov after 16:00 | Changed | The build used run 4 (index of 11-30 17:38, 63,999,558 docs). The pull stopped at 72 % → #65. RankCov failed at 16:1x → #63, written 12-02 04:14. The #45 record is not written yet |
| Merge #58, #59 before 11-30 15:00; #60 before the Dec 15 restart | Done / changed | #58, #59 merged 11-30 00:31. #60 closed 12-05, because the Dec 1 data contradicts it (§7.1). #64 sets the swap deadline instead |
| Get #61, #62 reviewed; open the partial-coverage issue | Deferred | Dec 8 work came first. The switch-back window 12-17 … 12-27 is still open |
| Time the uncrawled pool; lock a shadow list before 12-08 | Deferred | The TA's Dec 8 request and the delta lane took the week. Nobody has answered the uncrawled question yet |

## 4. Dec 1 result: where the golden URLs go

```text
random, 7,779 golden URLs                          owner
  discovered  ███████████████████████████   54.8 %   crawler
  crawled     █████████████████             34.4 %   crawler
  indexed     ██████████████                27.2 %   isel list     = 79 % of crawled
  ranked      ██████                        12.0 %   isel search   = 44 % of indexed
head, 7,102 golden URLs
  discovered  ███████████████████████████   54.4 %
  crawled     ██████████████████            35.6 %
  indexed     ██████████████                28.1 %   = 79 % of crawled
  ranked      █████                         10.7 %   = 38 % of indexed
```

Golden rows that were crawled but not on the list (both tags, 1,117 rows, checked 12-05 against the 11-29 export):

| Cause | Rows | Share | What can fix it |
|---|---|---|---|
| In the export, but scored below the cut | 752 | 67 % | A better model or a list larger than 64M. No current work fixes it |
| First fetched after the snapshot (11-29 02:17) | 297 | 27 % | A fresher list: #64 for Dec 8, the delta lane #66 |
| First fetched on G | 46 | 4 % | Nothing before G |
| Other | 22 | 2 % | — |

## 5. What changed and why

### 5.1 #63: Dec 1 gets its RankCov (bug fix, merged 12-02)

- **Problem:** at 16:1x on 12-01 the rank job passed every check, then failed 3 times when it saved its snapshot. A word check refused any JSON with "secret" or "token". Batch 23 had "victoria secret" and URLs like `.../crypto-token-crashes`.
- **Change:** the word check no longer refuses writes. It now only shortens exception text that looks like a credential.
- **Why:** DSNs come only from the environment and go straight to psycopg. No record holds one, so the check refused real data and caught nothing.
- **Result:** the TA deleted the failed record. The job wrote Dec 1 at 12-02 04:14, 12 h late. Unit 627 passed, integration 73 passed.

### 5.2 #64: a fresh list for Dec 8 (process change, merged 12-05)

- **Problem:** Dec 8 is a head-only batch of Dec 1–8 trends. Without a cycle it would use the 11-29 list, 9 days old.
- **Change:** every December golden day gets a cycle. It starts at G-2 02:15 and must swap by G-1 15:00, when rank pulls and builds. A late cycle keeps the old list. The PR has one rollout checklist for Dec 8 and Dec 15, as the TA asked.
- **Why:** on batch 23 the last 7 days before the cut gave head 3.48 pt indexCov. A swap after G-1 15:00 leaves G no index of its list, so rank would refuse G.
- **Result:** deployed 12-05. On 12-06 the Dec 8 cycle exported crawlerdb from 02:16, trained by 10:04, and is scoring.

### 5.3 #65: the G-1 title pull always finishes (architecture change, merged 12-05)

- **Problem:** on 12-01 the pull wanted 31.9M docs and asked 72 % before the 17:30 build stopped it. Every pull started from zero. A G-1 swap (#66) would reset it again.
- **Change:** a pull keeps the rows that it already has for wanted docs, and asks only the rest. A stopped pull resumes. After G is final, rank pre-pulls the next G's list on non-guard days. G-1 then asks only for docs that a later swap adds.
- **Why:** lookups cost 0.26 s (median, probed 12-04), so one 150-min window holds about 25M URLs. The rest must move to earlier days.
- **Result:** the 12-05 pre-pull asked 2.50M docs in 27 min and completed. Unit 658 passed, integration 81 passed.

### 5.4 #66: the G-1 delta lane (architecture change)

- **Problem:** the list is cut on G-2. A page first fetched after the cut can never get in, and on Dec 1 this cost 297 golden rows.
- **Change:** on G-1 at 09:10 the lane scans pages fetched since the snapshot (3 sessions, ~2.6 h). It scores them with the live model and keeps the best 64M of old and new pages. It swaps by 14:30, before rank's 15:00 pull. Modes are off, dry_run and publish.
- **Why:** §7.1 compares this with early, repeated full re-scoring. The delta costs about 15 % of one full run (2.6 h of 17.5 h) and sees pages 15 h newer.
- **Result:** unit 709 passed, integration 82 passed. The TA approved the scan load. December is set to dry_run: Dec 7 writes a shadow list and swaps nothing. Merged 12-06 14:47 (`4a0abbe`). Host2 runs `delta` and `rank` from it since 14:48.

## 6. Process change: the G-1 timeline

```text
Before (Dec 1)
  G-2 02:15  refresh: export → score → swap (19:47)
  G-1 15:00  rank: pull titles from zero (31.9M docs) → stopped at 72 % by the build
  G-1 17:30  rank: build the index
  G   16:00  rank: refused at the snapshot write → written 12-02 04:14 after #63
After (Dec 8 on)
+ G-7 …      rank: after G-7 is final, pre-pull the live list's titles   (#65)
  G-2 02:15  refresh: export → score → swap, deadline G-1 15:00          (#64)
+ G-1 01:40  rank: pre-pull the new list's added docs, 6 h after the swap (#65)
+ G-1 09:10  delta: scan new pages → score → top 64M → swap by 14:30    (#66)
                    Dec 7: dry run (shadow only). Dec 14: publish if Dec 8 checks out
  G-1 15:00  rank: pull only docs not pulled yet; a stop resumes         (#65)
  G-1 17:30  rank: build the index → G 00:00 pin → G 16:00 RankCov       (#63)
```

## 7. Studies this week

### 7.1 Early, repeated full re-scoring vs a G-1 delta (12-05, Host2 read-only)

| | A: start early, full re-select every day | B: G-1 delta (#66) |
|---|---|---|
| Cost per run | 17.5 h: export 2.50B rows 8.1 h, score 9.1 h, select 0.2 h | ~2.6 h scan (7.9 session-hours), new pages only |
| Newest page the list sees | ~G-2 21:00 | ~G-1 12:00, 15 h newer |
| Δ indexCov (est.) | ≤ 0. Each day earlier costs 0.23–0.45 (random) / 0.39–0.93 pt (head) | **+0.59–0.66 / +1.04–1.27 pt** |
| Δ RankCov (est.) | +0.04–0.08; +0.15–0.16 if all pages were fetched | **+0.20–0.28 pt** |

Why A cannot reach all 64M:
- **The recrawl tops out at 82.6 %.** Six days after the swap, 80.2 % of the list had text and 2.4 % was queued. 17.4 % will never get text: 403 (5.04M), challenge pages (2.03M), empty 200 (1.57M), 404/410, robots.
- **Per-host speed limits the queue, not the start time.** 27 hosts hold 95 % of the 1.52M queued pages. ESPN fetches about 45k per day. The Guardian has answered 403 since 11-09.
- **An earlier cut loses new golden pages.** 297 rows (288 URLs) were first fetched after the 11-29 snapshot. None of them was in the export.

Why B is safe: 76–82 % of fresh golden pages pass the cut, against 4.6–5.5 % of all fresh pages. The bottom 2M of the list, which B pushes out, held only 8 golden rows.

### 7.2 Where the Dec 1 index got its text (12-06, Host2 read-only)

The list swapped in on 11-29 19:47. The build read the recrawl text on 11-30 17:38. Docs kept from the 11-02 list had 28 days of recrawl. New docs had 22 h.

| Run 4 list at the build | Kept from the 11-02 list | New on 11-29 | All |
|---|---|---|---|
| Recrawl time before the build | 28.3 days | 21.8 h | — |
| Recrawl text from before the swap | 27.12M (80.0 %) | 0 | 27.12M (42.4 %) |
| Recrawl text fetched after the swap | 0.01M (0.0 %) | 5.72M (19.0 %) | 5.72M (8.9 %) |
| Fetched, but a challenge or empty page | 1.54M (4.6 %) | 0.19M (0.6 %) | 1.74M (2.7 %) |
| Not fetched by the recrawl yet | 5.23M (15.4 %) | 24.20M (80.4 %) | 29.42M (46.0 %) |
| Docs | 33.89M | 30.10M | 64.00M |

- 31.16M docs (48.7 %) had no recrawl text. The build gave 21.49M of them a crawlerdb title or anchor (33.6 % of the list). 9.68M (15.1 %) kept only their URL words.
- **Check:** this split reproduces the build record exactly: 29,424,816 URL-only docs and 240,061 challenge docs.

| Listed golden (random / head) | Docs | Share | Hit rate |
|---|---|---|---|
| Recrawl text from before the swap | 1,248 / 1,016 | 59.0 / 51.0 % | 47.8 / 42.3 % |
| Recrawl text fetched after the swap | 246 / 329 | 11.6 / 16.5 % | 42.7 / 38.0 % |
| No recrawl text, crawlerdb title or anchor | 559 / 588 | 26.4 / 29.5 % | 41.7 / 34.5 % |
| No recrawl text, URL only | 62 / 59 | 2.9 / 3.0 % | 4.8 / 5.1 % |
| All | 2,115 / 1,992 | 100 % | 44.3 / 38.2 % (937 / 761) |

- **crawlerdb titles carry a quarter of RankCov.** They gave 233 / 203 hits, which is 24.9 % / 26.7 % of the official ranked count. #65 makes this pull finish.
- **A title ranks almost as well as page text.** URL-only docs almost never rank (6 of 121). This agrees with §7.3: fresher text gains nothing.
- Golden is counted per doc. Two URLs share one doc, so each tag has one doc fewer than Metric's 2,116 / 1,993. The hit counts match Metric exactly.

### 7.3 Revisit: does stale page text cost RankCov? (12-06, approved by the TA)

- **Method:** I refetched 1,930 golden pages within rank 4M through the crawler API, which does not write crawlerdb. Two clones of the pinned Dec 1 index differ only in the 1,209 changed pages. Both run the production query path. I wrote the decision rule before the run: |Δ| < 0.2 pt keeps revisit off.
- **Checks:** the production query path reproduced all 14,672 Dec 1 rows. I dropped a small scratch index, because all 10 of its differences went one way.

| Tag | Old text | New text | Δ RankCov | Lost / gained | p (McNemar) |
|---|---|---|---|---|---|
| random | 937 (12.045 %) | 933 (11.994 %) | −0.05 pt | 5 / 1 | 0.22 |
| head | 760 (10.701 %) | 759 (10.687 %) | −0.01 pt | 4 / 3 | 1.0 |

- **Why so small:** the query takes the best field only (`best_fields`), and title and URL words count double. Of 1,666 hits, the title wins 74.1 %, URL words 24.2 %, body 1.7 %. Only 4.6 % of refetched titles changed.
- **Found:** a refetch can overwrite good text with a 200 error page (uscourts.gov: "Page Not Accessible"). Score pages change after the event ("Live Score" → "Final Score").
- **Decision:** revisit stays off. It needs no PR.

### 7.4 Ranking formula: about 90 variants against the deployed one (12-06)

- **Method:** 1,929 Dec 1 keywords, split by sha256 into dev (926) and a locked test half (1,003). Paired bootstrap, 10,000 draws. Three candidates were fixed before I read the test half. The deployed formula (B0) reproduced all 14,672 rank rows.
- **Worse on dev:** BM25F (`combined_fields`), `tie_breaker` 0.3–1.0, `most_fields` (−2.73 pt), phrase boosts, saturating prior curves, and 19 of 20 title/URL weight pairs.
- **Candidate FB:** `host_cap` 2 → 3, `minimum_should_match = "2<75%"`, prior boost 0.193 → 0.3.

| Test half (1,003 keywords) | Δ random [95 % CI] | Δ head [95 % CI] |
|---|---|---|
| FB | **+0.60 [+0.20, +1.00]** | **+0.44 [+0.06, +0.82]** |
| FC: host_cap 3 + msm | +0.48 [+0.12, +0.85] | +0.19 [−0.14, +0.52] |

- FB passes rules 1 and 2 (Holm p = 0.015). Rule 3 needs Dec 8: head must not drop.
- FB's median query time is 44 ms, against 60 ms for B0, because msm scores fewer pages.
- **Ceiling:** 24 % of golden URLs are in no candidate's top 200. LightGBM re-ranking gives +0.41 pt (p = 0.14). More gain needs signals that we do not have, for example link counts.

## 8. Key decisions

| Decision | Why | Trade-off |
|---|---|---|
| Close #60 and keep the G-2 start | On Dec 1, G-4 cost 0.46–1.82 pt indexCov for 0.10–0.13 pt RankCov | New docs get ~22 h of recrawl before the build, not ~70 h (§7.2) |
| Freshen the list once on G-1 (#66), not by daily full re-scoring | 15 % of the cost, 15 h newer pages, est. +1.0–1.3 pt head indexCov | One more swap on G-1. Rollback works only until 17:30 |
| Dry-run the delta on Dec 7, publish only on Dec 14 | A shadow scored on Dec 8 golden tests the lane before it changes a measured list | Dec 8 forgoes the delta gain |
| Pre-pull titles on non-guard days (#65) | One G-1 window holds ~25M lookups, and Dec 1 wanted 31.9M | crawlerdb gets 3–4 h of reads per cycle. A kept title is never refreshed |
| Drop the word check on JSON writes (#63) | It refused golden keywords and guarded no path | A DSN put into a record later would not be caught at write time |
| Keep revisit off | Δ RankCov −0.05 / −0.01 pt, under the 0.2 pt rule | Event pages keep text that is up to 34 days old |
| Ship FB only after Dec 8 confirms | The test half is used up. A second batch guards against a lucky split | Dec 8 ranks with B0 |

## 9. Risks and asks

| Risk | Impact | Ask | Owner |
|---|---|---|---|
| The Dec 8 cycle misses Dec 7 15:00 | Dec 8 keeps the 9-day-old list. Rank still works | I check the swap on Dec 6 ~19:40 and on Dec 7 morning | Me |
| The delta publishes a bad list on Dec 14 | The measured list changes on G-1 | I report the Dec 7 shadow on Dec 8 golden by Dec 10. Switch `delta.mode` to publish only if it gains | Me, then TA |
| FB changes every team's RankCov | A query change late in the term | Approve a config-only PR after the Dec 8 check, deployed to rank before Dec 15 16:00 | TA |
| #61, #62 are unreviewed for the switch-back | Jan 1 gets no RankCov, or a refused one | Review #61, #62 and a `swap_margin_min = 540` default PR before 12-17 | TA |
| 752 rows score below the cut | 67 % of the crawled golden that we miss | No ask. I study the model after Dec 15 | Me |

## 10. Next week and links

1. Dec 7: the Dec 8 list swaps before 15:00, and the delta dry run ends `done`.
2. Dec 8 after 16:00: RankCov is written. I score the Dec 7 shadow and FB on Dec 8 golden.
3. If FB's head is not negative, I open the config PR. It needs approval.
4. By Dec 10: publish or keep dry_run for Dec 14, based on step 2.
5. Before 12-17: #61, #62 and the default `swap_margin_min` PR are reviewed. I record the Dec 1 cycle in #45.

| What | Where |
|---|---|
| Upstream PRs | WSE #58 (`d42ab56`), #59 (`fc3692c`), #63 (`fed5764`), #64 (`d763569`), #65 (`95d2fc9`), #66 (`4a0abbe`) merged; #60 closed; #61, #62 open |
| Studies | [Early scoring vs delta](https://claude.ai/artifact/LnvtV3bSG4xfWeVvtUmFXa), [Revisit experiment](https://claude.ai/artifact/7q3kLK9rtk8XTj4kRAcHD2), [Rank formula](https://claude.ai/artifact/Y4StJPegwsYwqwyaioqfGa) |
| Study files | Course dir `ISEL_EARLY_VS_DELTA_2026-12-05.md`, `REVISIT_EXPERIMENT_2026-12-06.md`, `RANK_FORMULA_STUDY_2026-12-06.md`; Host2 `~/verify-1205/`, `~/exp-revisit-1206/`, `~/rk-1206/` |
| Records | Host2 `~/isel/work/rank/2026-12-01.json`, `2026-12-08.json`; metricdb `metric_*set_total` (2026-12-01). §7.2: `/data/isel/text` files written before 11-30 17:38, build record `isel-text-20261130t173809733261z.json`, the live index |
| Design | WSE `IndexSelectionV2/docs/DESIGN.md` §11–12, `TEXT_INDEX.md` ("The rank job"), `config/december-2026.toml` |
| Deployed | Host2 rank and delta `4a0abbe-20261206`, refresh `d763569-20261205`; Host1 `metric:course-499e284-20261128` |
| Commits | Upstream `main`: 6 squash merges (above) |
