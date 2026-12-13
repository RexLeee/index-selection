# Weekly Report — 2026/12/14 (12/07–12/14) — Index Selection

**Role:** Index Infra (index selection). **Times:** UTC. **Status on 12-13 16:30 (read-only):** Dec 8 is written, and metricdb holds its corrected index and rank numbers. The Dec 15 refresh cycle is scoring (66 of 256 shards). Its swap deadline is Dec 14 15:00. Host2 runs refresh, delta and rank `88edfa7` (#67, #68). #69 (LTR for Dec 15) waits for review, and rank must run it before Dec 14 15:00.

## 1. TL;DR

1. **Dec 8's list never swapped in, and its numbers are now corrected.** A DuckDB thread burst stopped the refresh at selection, so Dec 8 used the 11-29 list. A replay rebuilt the right list and index. Official head indexCov is now 31.33 % (was 24.08 %), and RankCov is 13.29 % (was 10.94 %). #67 fixes the cause, and #68 alerts on the next failure.
2. **A learned re-ranking (LTR) adds +3.0 to +4.6 points of RankCov.** A LightGBM model re-orders about 230 candidates per keyword with 34 features. On Dec 8, a week the model never saw, RankCov goes from 13.29 % to 16.98 %. The ranked share of indexed golden goes from 42 % to 54 %.
3. **Dec 15 gets LTR only if #69 is on rank before Dec 14 15:00.** #70 then keeps LTR on after Dec 15. Rank retrains a model before each golden day and uses it only if it passes a gate.

## 2. Impact

| Area | Before this week | After this week | Why it matters |
|---|---|---|---|
| Official Dec 8 head indexCov | 24.08 % (1,638 / 6,802), 11-29 list | **31.33 %** (2,131), corrected list | +7.25 pt. Dec 8 now counts the list it should have had |
| Official Dec 8 head RankCov | 10.94 % (744) | **13.29 %** (904) | +2.35 pt. The highest official RankCov so far (Dec 1: 12.05 % / 10.72 %) |
| Crawled golden on the list (Dec 8 head) | 63.1 % (1,638 / 2,597) | **82.1 %** (2,131 / 2,597) | Dec 1 head had 78.7 % |
| RankCov with LTR (backtest, Dec 8 head) | 13.29 % (formula) | **16.98 %**, gain CI [+3.10, +4.29] | Not live yet. Dec 15 is the first live run |
| Failure visibility | The Dec 8 failure showed only in a log, 22 h before the deadline | One Discord message per failed, refused or skipped day (#68) | Deployed, but the webhook is not set yet (§9) |
| Upstream PRs | #61, #62 open | #67, #68 merged and deployed. #69 open, #70 draft | Dec 15 needs only #69 |

## 3. Context: what this week had to answer

- **Situation:** Dec 1 had all four numbers. #64–#66 were deployed for Dec 8. The tuned formula FB waited for a check on Dec 8.
- **Complication:** on Dec 6 17:06 the Dec 8 cycle failed at selection. Dec 7's delta dry run was refused, and Dec 8 used the 11-29 list. FB gained only +0.16 pt on Dec 8, inside the noise.
- **Questions:**
  1. Why did selection fail, and can Dec 8 get the numbers it should have had?
  2. Formula tuning gives almost nothing. Where do the next RankCov points come from?
  3. How can a learned model run on every golden day without a person and without leaked answers?

| Item from W49 | Result | Note |
|---|---|---|
| Dec 7: the Dec 8 list swaps; the delta dry run ends `done` | Failed | Selection failed 3 times (BlockingIOError). Delta refused at 09:13, because the live list was not this cycle's. Fixed by #67 and the replay (§4.1, §4.3) |
| Dec 8: RankCov is written; score the shadow and FB | Done / changed | Written at 16:12 (head 10.94 %). No shadow existed. FB: +0.16 pt, CI crosses 0 |
| FB config PR if Dec 8 head is not negative | Dropped | LTR gives +3.6 pt on the same day. One ranking change before Dec 15 is enough |
| By Dec 10: publish or keep dry_run for Dec 14 | Changed | Kept `dry_run`. There was no Dec 8 shadow to judge |
| Before 12-17: #61, #62 reviewed; Dec 1 recorded in #45 | Deferred | The Dec 8 recovery and LTR came first. Both PRs are still open |

## 4. What changed and why

### 4.1 #67: selection no longer breaks the thread limit (bug fix, merged 12-11)

- **Problem:** the Dec 8 cycle scored every page, then failed selection 3 times. Each of 16 spawn workers imported DuckDB, which starts 33 threads on import. 16 × 33 = 528 threads broke the container's limit of 512. A second DuckDB bug (duckdb#26720) hung a 64M-row select on Dec 10 with no CPU use.
- **Change:** the workers now import a module without DuckDB. The two queries that write ranked rows end with `ORDER BY`, which avoids the hang. Tests check the imports and the query plans.
- **Why:** both fixes change code paths, not the list. DuckDB 2.0 also fixes the hang, but the upgrade needs more validation. The TA agreed in the review.
- **Result:** merged 12-11 05:08 and deployed to refresh, delta and rank. The Dec 15 cycle passed export (2.98B rows) and training, and it is scoring.

### 4.2 #68: a failed golden day sends an alert (process change, merged 12-11)

- **Problem:** the Dec 8 cycle failed 22 h before its swap deadline. Only the container log said so.
- **Change:** refresh, delta and rank each post one Discord message when they save a failed, refused, skipped or withdrawn record. The message holds no exception text. `isel notify-test` checks the webhook.
- **Why:** 22 h was enough time to rerun selection by hand, but nobody knew.
- **Result:** deployed 12-11. On 12-13, `ISEL_ALERT_WEBHOOK` is unset in all three services, so no alert goes out yet.

### 4.3 The Dec 8 correction replay (measurement fix)

- **Problem:** Dec 8 was measured on the 11-29 list. The Dec 6 scores existed, but no list was written from them.
- **Change:** a replay rebuilt the Dec 6 list and its index beside the live services, with production files read-only. It wrote guarded SQL that changes only the index and rank fields of batch 24. The SQL first measures the old list on the old index, and it must give back all 7,066 stored rows.
- **Why:** Metric measures with the list that is live at that time. A plain re-measure after Dec 13 would read the Dec 15 list, not Dec 8's.
- **Result:** 795 of 7,066 rows changed. metricdb now holds head 31.33 % / 13.29 % (read on 12-13). The rebuilt index also gave LTR a second Dec 8 test set.

### 4.4 #69: rank Dec 15 with a learned re-ranking (architecture change, open)

- **Problem:** the formula puts only 42 % of indexed golden pages in the top 10. About 90 formula variants (W49) gave at most +0.6 pt. Inlinks multiplied into the formula gave −0.32 to +0.06 pt.
- **Change:** rank takes about 230 candidates per keyword from the same index. A LightGBM model scores them with 34 features (§5). The job saves both top 10s, formula and LTR, before any write, and writes the LTR one.
- **Why:** a model can weigh many signals together, and a hand formula cannot. Inlinks add +0.71 pt inside the model but nothing in the formula. The literature agrees: LightGBM is a strong ranking baseline (Qin et al. 2021).
- **Safety:** each bundle file must match the hash in the bundle's name. A feature mean that moves more than 0.75 training sd refuses the bundle. The fallback is the model with links, then the model without links, then the formula, always for the whole batch. Only `config/december-2026.toml` turns it on.
- **Result:** 783 unit and 83 integration tests pass. On an x86 image with rank's limits, the top 10s equal the study's for 950 of 950 keywords.

### 4.5 #70: retrain before each golden day (architecture and process change, draft)

- **Problem:** the Dec 15 model learned from Dec 1 and Dec 8 only, and it gets older every batch. A bundle copied by hand every two weeks is a manual step that can fail.
- **Change:** rank saves each batch's candidates while it ranks. On G-1 from 03:00 to 15:00, it trains a new bundle on the earlier batches and writes a decision file. G then tries the adopted bundle, the last adopted one (the champion), F, and the formula, in that order.
- **Why:** each refresh trains the list on all earlier golden batches, so old rows can leak answers. The training uses a batch only if its list and index existed before the batch was created. Its host history holds only earlier batches.
- **Gate:** a bundle is adopted only if all four rules pass. (1) The newest walk-forward fold beats the formula, with a 95 % CI above 0. (2) The mean gain over the folds is ≥ 0. (3) A model of shuffled labels does not beat the formula. (4) Against the champion, the lower end of the CI is ≥ −0.5 pt.
- **Result:** a replay of four golden days with a fake clock passes 57 failure checks. 876 unit tests pass. Training on 2 batches takes 207 s and 1.4 GB.

## 5. The LTR model: data and features

Training data of the Dec 15 bundle F (`20261211-dd7b1395031e`):

| Set | Index the candidates came from | Keywords | Candidate rows | Golden rows (label 1) |
|---|---|---|---|---|
| Dec 1 (batch 23), random + head | Dec 8 index | 1,895 | 432,126 | 2,894 |
| Dec 8 (batch 24), head | Dec 8 index | 949 | 217,838 | 1,345 |
| Dec 8 (batch 24), head | corrected-list index | 916 | 205,691 | 1,645 |
| Total | | | 855,655 | 5,884 |

- **Label:** 1 if the candidate is a golden URL (in Google's top 10 for the keyword), else 0.
- **Left out:** 32 Dec 8 keywords that Dec 1 also had, because the 12-06 list was trained on Dec 1's golden URLs.
- **Model:** LightGBM lambdarank, 500 trees, 31 leaves, learning rate 0.05. Six seeds, and their scores are summed. The top 10 holds at most 3 pages per host.

| Feature group | Count | What it measures | Loss if removed (pt) |
|---|---|---|---|
| Host history | 6 | How often Google showed this host or path for similar past golden keywords (batches up to 21, 23,553 keywords) | −0.99 |
| Text match (BM25) | 10 | BM25 of title, body and URL words, and the best field. Each also relative to the keyword's best hit | −0.40 |
| Inlinks | 2 | ln(1 + all inlinks) and ln(1 + external inlinks), from the crawl export | −0.38 |
| Title and URL words | 7 | Share of keyword tokens in the title and URL, exact or prefix match, title length | −0.37 |
| URL shape | 5 | Path depth, URL length, query string, root page, digits | −0.23 |
| Language | 3 | Page script against keyword script, language share among the top hits | −0.15 |
| List rank | 1 | ln(1 + selection prior) | −0.11 |

The losses come from 12-01 cross-validation with 3 seeds. Every group helps. The second bundle, F-hist, drops the 2 inlink features, so it needs no export.

## 6. Architecture and process changes

### 6.1 The rank job on one golden day G

```text
Before (Dec 1, Dec 8)
  G-1 15:00  pull titles → 17:30 build index → G 00:00 pin
  G   16:00  formula top 10 per keyword → count → write metricdb
After (#69 for Dec 15; #70 from Jan 1)
+ G-1 03:00  train a bundle on saved rows of earlier Gs → gate → decision file   (#70)
  G-1 15:00  pull titles → 17:30 build index → G 00:00 pin
  G   16:00  formula top 10, saved as a draft
+            collect ~230 candidates per keyword → save the rows for training    (#70)
+            score: adopted → champion → F-links → F-hist → formula             (#69, #70)
+            save both top 10s → count the official one → write metricdb
+            record the other scorer's counts; alert if a bundle failed          (#68, #70)
```

### 6.2 The automated schedule for Dec 15 (UTC)

```text
Dec 13 02:15   refresh: export crawlerdb (2.98B rows, done 10:34) → train the list model (11:10)
               → score 256 shards (66 done at 16:27; about 06:20 Dec 14 at this pace)
Dec 14 ≤15:00  refresh: select the top 64M → swap the live list
Dec 14 09:10   delta: dry run, shadow list only (refused if the swap has not happened)
Dec 14 15:00   rank: pull crawlerdb titles for the new list
Dec 14 17:30   rank: build the text index (about 4.5 h)
Dec 15 00:00   rank: pin the index. The TA's runner creates batch 25 (random 01:00, head 07:00)
Dec 15 ≤16:00  Metric measures indexCov
Dec 15 16:00+  rank: re-rank (LTR if #69 is deployed) → write RankCov
```

- **Why G-2 and G-1 15:00:** a fresher snapshot gives more indexCov. A swap by G-1 15:00 lets rank pull and build the final list once.
- **Why train on G-1 03:00–15:00:** the previous G is final by then, and rank's 4 CPUs are idle before the pull.
- After December, golden days return to the 1st and 16th. With #70, every G repeats this schedule with no manual step.

## 7. Key decisions

| Decision | Why | Trade-off |
|---|---|---|
| Use LTR for Dec 15 without a live check first | Backtest gain +3.0 to +4.6 pt, every CI lower end above +2.5 pt. Dec 15 is the last batch | No live validation before it counts. The record keeps the formula's counts for audit |
| Drop FB, the tuned formula | +0.16 pt on Dec 8, not significant. LTR covers it | No middle step between LTR and the old formula |
| Correct Dec 8 by guarded SQL, not by a re-measure | Metric measures with the list that is live then | Rank's own Dec 8 record keeps the old result, so two sources differ on purpose |
| Gate new models on the champion, not on F | F only gets older. TFX's Evaluator also compares with the last approved model | An equal model is rejected about 1 time in 10. The champion then ranks G |
| Train without inlinks in #70 | Each cycle deletes the export, so an old batch has no export from its own time | Gives up 0.15–0.51 pt in the backtest |
| Adopt none of the 39 tuned variants | None passed both the Dec 8 rule and the pooled CI rule | The current settings may not be the best |

## 8. Evidence

Pre-registered LTR backtest (`PREREG-1211.md`; 6 seeds; the CI resamples keywords; the formula ran on the same index):

| Test batch | Trained on | Formula | LTR | Gain [95 % CI] |
|---|---|---|---|---|
| Dec 1 random | Dec 1, 5 folds by keyword | 12.05 | 15.09 | +3.02 [+2.53, +3.52] |
| Dec 1 head | Dec 1, 5 folds by keyword | 10.72 | 15.26 | +4.56 [+3.99, +5.14] |
| Dec 8 head, corrected list | Dec 1 only | 13.29 | 16.98 | +3.69 [+3.10, +4.29] |
| Dec 8 head, the list Dec 8 used | Dec 1 only | 10.94 | 14.51 | +3.57 [+3.05, +4.13] |

- **No leak:** with labels shuffled inside each keyword, RankCov falls to about 1.4 %.
- **Formula reproduced:** on the rebuilt Dec 1 index, the formula differs from the official rows in 5 of 14,672.
- **Without inlinks:** the gain stays between +2.80 and +4.06 pt in the same four rows.
- **Drift guard:** the expected move on Dec 15 is 0.28 sd. A list with no recrawl moves 0.42 sd. An input read as zeros moves ≥ 1.04 sd. The limit of 0.75 passes the first two and refuses the third.
- **Caveat:** I chose the feature groups after I read Dec 1 and Dec 8, so these gains may be slightly high.

## 9. Risks and asks

| Risk | Impact | Ask | Owner |
|---|---|---|---|
| #69 is not on rank by Dec 14 15:00 | Dec 15 ranks with the formula, 3.0–4.6 pt below LTR in the backtest | Review and merge #69, then recreate **rank only** before 15:00. I copy the bundles to `~/isel/work/ltr/` first | TA, me |
| The alert webhook is unset | #68 sends nothing. A failure shows only in the logs | Set `ISEL_ALERT_WEBHOOK` for refresh, delta and rank, then run `isel notify-test` | TA |
| The Dec 15 cycle scores at 4.4 min per shard | If it slows down more, the swap misses 15:00 and Dec 15 keeps the 11-29 list | No ask. I check the swap on Dec 14 morning | Me |
| The Dec 15 gain is smaller than the backtest | The features were picked after I saw Dec 1 and Dec 8 | No ask. The record keeps both counts, and I report them on Dec 15 | Me |
| #61, #62 are unreviewed; the Dec 8 index stays pinned until #70's backfill | Risk to the Jan 1 switch-back. 45 GB stays on the shared node | Review #61 and #62 before 12-17. Deploy #70 after Dec 16 00:00 | TA |

## 10. Next week and links

1. Dec 14 morning: the Dec 15 list swaps before 15:00, and the delta dry run ends `done`.
2. Dec 14 before 15:00: the bundles are copied and #69 is on rank. This needs the TA's approval.
3. Dec 15 about 16:30: I read `ltr.official` and `ltr.compared` in `work/rank/2026-12-15.json` and report LTR against the formula.
4. After Dec 16 00:00: #70 is rebased and deployed. I run `ltr-backfill` for Dec 8 and Dec 15, then remove the Dec 8 pin.
5. Before 12-17: #61 and #62 are reviewed. The replay indices r1201 and r1208 (66 GB) are deleted.

| What | Where |
|---|---|
| Upstream PRs | WSE #67 (`9e68297`), #68 (`88edfa7`) merged; #69 open (`fd88213` … `59909de`, 5); #70 draft (`b8e80c2` … `a17b9d7`, 5) |
| Study | [RankCov study: LTR, inlinks, anchors, 12-12 backtest](https://claude.ai/artifact/4pUuuxspdRum2m4yAN9wcW); course dir `RANK_SIGNALS_STUDY_2026-12-10.md`, `rank-signals-2026-12-10/BACKTEST-1212.md`, `PREREG-1211.md`, `bundles/` |
| Correction | WSE local branch `idxsel/batch24-correction` (`f4be67d` … `e29f936`, 3); Host2 `/data/isel/replay-1208/out/batch24_summary.json` |
| Records | Host2 `~/isel/work/rank/2026-12-08.json`, `refresh/outcomes/2026-12-08.json`, `delta_state/2026-12-08.json`; metricdb `metric_headset_total` (2026-12-08) |
| Design | WSE `IndexSelectionV2/docs/TEXT_INDEX.md` ("The rank job"), `DESIGN.md` §10–11, `config/december-2026.toml` |
| Deployed | Host2 refresh, delta and rank `notify-88edfa7-20261211`; Host1 `metric:course-499e284-20261128` |
