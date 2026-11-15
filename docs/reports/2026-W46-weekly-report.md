# Weekly Report — 2026/11/16 (11/09–11/16) — Index Selection

**Role:** Index Infra (index selection). **Times:** UTC. **Status on 11-15 (checked 14:35, read-only):** the 64M list (run 3) is still live on selectdb `:5445`, now at schema 0004. The recrawl runs #36 since 11-11 and reaches its 14-day deadline on 11-16 09:54. The TA's OpenSearch node on Host2 holds no index. The automatic list refresh (#44) is open.

## 1. TL;DR

1. **The 14-day recrawl ends near 72 % real text, not 100 %.** On 11-15, 86.1 % of the list was fetched and 71.4 % had real text. 23 hosts hold 96.8 % of the docs still to send. Most of those docs sit on hosts that refuse us or serve a WAF page.
2. **The list is now the limit, so I built the path for a new list to go live on its own.** On batch 21, only 61 % of the crawled golden URLs are on the list, against 95 % / 91 % on batch 20. #43 (merged) keeps fetched text across a swap. #44 (open) refreshes the list before each golden day.
3. **Search can now find listed pages that have no text, but nothing is served yet.** Four local branches give 11.51M text-less listed docs a document. Batch 22 (11-16) is the first clean read of the ranking.

## 2. Impact

| Area | Before this week | After this week | Why it matters |
|---|---|---|---|
| Upstream delivery | #22, #23, #30, #36 in review | **6 PRs merged:** WSE #22, #30, #23 (11-08), #36 (11-09), #43 (11-14); WebCrawler #106 (11-09) | The text index, the YugabyteDB reader and the recrawl fixes are all in `main` |
| Recrawl on Host2 (live) | 11-08: fetched 82.9 %, real text 69.2 % | 11-15: fetched **86.1 %**, real text **71.4 %** | +1.45M pages with real text. But results per day fell from 24.49M (11-03) to 0.41M (11-14) |
| Official batch 21, indexed rate (head / random) | 9.55 % / 8.23 %, goto links as is | **19.62 % / 16.94 %**, links resolved by the Metric team (#42) | Batch 21 can be read now. I reported the links at the midterm |
| Planner query for idle hosts (local, 1M docs) | 505 ms, 190,024 buffers | **0.34 ms, 550 buffers** | It fixed the #36 review blocker: two 25 GB scans per idle host, under the cycle lock |
| List refresh | 11 commands by hand per list | **1 service.** 462 unit and 73 integration tests pass; not deployed | A new list can go live every golden day without an operator |

"Real text" means status 200, at least 200 characters, and no known challenge page (#38).

## 3. Context: what this week had to answer

- **Situation:** on 11-08, the 64M list was live and 82.9 % of it was fetched. The 52M text index was built but not served. Four PRs were in review.
- **Complication:** the recrawl slowed down as small hosts finished, and the deadline is 11-16 09:54. The list comes from a 10-11 crawl snapshot, and batch 21 shows how much that costs.
- **Questions:**
  1. Why does the 64M list not finish in 14 days, and what can still be fixed?
  2. How can a new list go live every golden day without losing fetched text?
  3. How can search find listed pages that have no text of their own?

**Last report's plan (midterm, 11-08) and what happened:**

| Midterm item | Result | Note |
|---|---|---|
| Merge and deploy #36 and #37 with migration 0004, then requeue once | Partly | #36 merged 11-09. The TA deployed `50d2082` with schema 0004 on 11-11 05:16. The requeue did not run: 1,642 `invalid_url` docs are still `gone` |
| Get #22 and #30 reviewed; serve `isel-text` | Partly | Both merged 11-08. The TA's OpenSearch node runs since 11-11 but holds no index. The 52M index is only on my experiment node |
| Read batch 22 once, by the frozen rule | Deferred | The Metric creates batch 22 on 11-16 at 12:00 (random) and 18:00 (head) |
| Agree with the TA how the Metric reads ranked | Open | `ranked_num` is 0 in every metricdb row |
| New snapshot, new list, recrawl, rebuild | Changed | I built the swap path instead of one manual run: #43 and #44 (§4.2). No cycle has run yet |
| Ask: goto links in golden sets | Done for batch 21 | #42 merged 11-12 and rewrote batch 21. #39, the fix for new batches, is still open |
| Ask: `manual_first` starves the normal crawl | Changed | My #106 (fair dispatch, a per-host cap for API work) merged 11-09. The crawler still runs its 11-07 image |
| Ask: run OpenSearch on Host2 for good | Done | The TA started a node on 11-11, on loopback `:9200` |
| Ask: mark WAF and challenge pages (#34) | Partly | #34 is open. The index now skips known challenge text, and a crawler fix targets the WAF hosts. Both are local (§4.3, §4.4) |

## 4. What changed and why

### 4.1 Recrawl deadline: why 64M does not finish in 14 days (measurement)

- **Problem:** the goal is the whole list by 11-16 09:54. Results per day fell from 24.49M (11-03) to 0.41M (11-14). Hosts with results each hour fell from 108 (11-08) to 20 (11-15).
- **Change:** I ran one read-only aggregate of `recrawl.doc` per host (11-15 04:00). I joined it with 3 days of job logs and Loki (the crawler's log store).
- **Why:** the crawler has spare room. Only 18–21 of 64 allowed jobs were in flight. The mean rate, 74 results/s, is above the 52.9 req/s that the plan needs. So the limit is each host's own pace.
- **Result:**
  - 2,211,284 docs can still go out before the deadline. 23 hosts hold 96.8 % of them (§7).
  - 46.3 % sit on 20 hosts that answer only 401–406. 18.1 % sit on ESPN, which serves only a WAF (web application firewall) challenge page.
  - en and zh Wikipedia share one download slot (the crawler's queue for a group of hosts). Each was idle about 35 of 72 hours. 267k of their docs are left, and both hosts serve real text.
  - 5,716,931 failed docs used up their attempts. They wait 30 days, to after 12-01. #36 chose this: only 0.18 % of first-403 docs were fetched later.
  - At the deadline, about 71.6 % of the list will have real text. This is an estimate from the 3-day rate.

### 4.2 List swaps: carry-over and the unattended refresh (architecture and process change)

- **Problem:** batch 21 shows that the 10-11 list holds only 61 % of the crawled golden URLs. A swap took 11 commands by hand. The text index also kept docs that had left the list.
- **Change:**
  - #43: a new list keeps each fetched doc's state, fetch time and text. Only new and unfinished docs go out. `recrawl-sync --dry-run` reports kept, added and dropped docs, and the days left per host.
  - #43: with `prior_file = "live"`, the text index holds only the live list's docs.
  - #44: `isel refresh --loop` runs as a compose service. From G−2 02:15, it exports, trains, scores and selects. Two gates run, then it publishes and swaps by G 11:00 (G is a golden day).
- **Why:** the midterm found that 72 % of batch 21's crawled golden URLs off the list were crawled after the snapshot. So the list must follow the crawl every cycle.
- **Result:** #43 merged on 11-14 with four follow-ups. On 11-15 I found a blocker for #44 on Host2. The YugabyteDB role `crawler` is not a superuser and cannot set `temp_file_limit`. So the shipped config cannot open any crawlerdb session. The fix is not committed yet. Deployed after 11-16 11:00, #44 starts its first cycle for G = 12-01.

### 4.3 Text index: listed pages without text (architecture change)

- **Problem:** the 52M index holds only docs with a text row. 11.51M listed docs have no title, description or body (the lookup's count on 11-15). 453,326 fetched docs on 7,595 hosts carry the same "Client Challenge" text. A newer challenge row also beat an older real page of the same doc.
- **Change:** four stacked local branches:
  - Each listed doc without text gets a URL-only document: its URL and its list rank.
  - A row whose payload hash is a known challenge page counts as a row without text. An older real row then wins.
  - `url_words` holds the URL with its escapes and `xn--` labels decoded. So `/wiki/%E6%9D%B1%E4%BA%AC` gives the word 東京.
  - `text-index-crawlerdb-text` reads the title and the first anchor from crawlerdb, one primary-key read per shard. It drops an anchor shared by over 100 docs: 513 such anchors covered 413,832 docs in a 1.86M-doc trial.
- **Why:** such a doc can still reach a golden top 10 through its URL words and list rank. The normal crawler read many of these pages before.
- **Result:** each step has unit tests and a test on a real OpenSearch node. One test covers the first three together. The crawlerdb lookup has run on Host2 since 11-15 13:41. The golden gain and the index size need a rebuild, so both are TBD.

### 4.4 Crawler identity for WAF hosts (architecture change)

- **Problem:** ESPN, the Reach plc papers and pbs.org answer the crawler's Chrome 121 user agent with an AWS WAF 202 page. About 1.35M listed docs hold that page as `fetched`. ESPN has 239,551 fetched docs and none with text.
- **Change:** in WebCrawler, the site policies send the bot user agent to those domains, and to fangraphs, broadwayworld and cdc.gov (403 to Chrome). The dispatcher now applies policy headers to every matched request. In isel, `recrawl-requeue` puts those fetched docs back in line.
- **Why:** a probe from Host2 got a full page with the bot user agent, from the same IP. Other sites need Chrome or reject the bot, so the rule is per domain.
- **Result:** both branches are local and not pushed. The gain is not measured.

## 5. Architecture and process changes

**List refresh.** Steps marked `+` are new:

```text
Before (by hand, once per list)
  pull-golden → pull-dims → pull-full → derive-sample → derive-positives → train
  → score-full → select-full → publish → swap → recrawl-sync               (11 commands)
After (#44, compose service `refresh`, one cycle per golden day G)
  + G−2 02:15: export crawlerdb; a lost connection resumes on the next tick
  derive → train → score → select
  + gate a: ≥ 30 % of doc_ids on the live list
  + gate b: ≥ 90 % of the live list's rate on the newest golden batch, per tag
  publish → swap (by G 11:00) → verify
  + recrawl-sync: fetched docs keep their state and text (#43) → keep only live and prev
```

**Text index build:**

```text
Before (#22, #30)
  text Parquet, newest row per doc, challenge pages included → index docs with text
  query: title^2, description, body, url.text (raw URL)
After (#43 merged; the rest local)
  + only the live list's docs (prior_file = "live")
  + challenge row → no text; an older real row wins
  + listed doc without text → URL-only doc (url, rank)
  + crawlerdb title and first anchor → title, anchor
  query: title^2, description, body, url_words^2 (decoded URL), + anchor
```

## 6. Key decisions

| Decision | Why | Trade-off |
|---|---|---|
| The refresh finds its next step from stamped outputs, not a progress file | A progress file written after the work deadlocks three steps after a crash | Every step must stamp its output with the cycle |
| The gates run before publish | A rejected run never reaches selectdb | The gates stop a broken model, not a slightly worse one. Rollback stays manual |
| A swap keeps each fetched doc's state and text | A doc fetched once need not go out again, and revisits are off | The text of kept docs ages. A doc that leaves and comes back is not fetched again |
| URL-only documents for listed docs without text | Their URL words and list rank can still hit | The index grows by up to 11.51M docs. The gain is not measured |
| Only the payload hash marks a challenge page | Short real pages keep their text | A new challenge page with an unknown hash still passes |
| The bot user agent per domain, not for all sites | Those domains serve the bot a full page; others need Chrome | A domain list to keep up, found by probes one domain at a time |

## 7. Evidence

**Official rates** (metricdb `metric_headset_total`, `metric_randomset_total`; batch 21 rows of 11-12, after #42). `ranked_num` is 0 in every row.

| Batch | Set | Crawled | Indexed | Indexed ÷ crawled |
|---|---|---|---|---|
| 20 (128M list) | head / random | 1,908 / 2,025 | 24.75 % / 23.02 % | 95.1 % / 91.3 % |
| 21, goto resolved (64M list) | head / random | 2,321 / 2,189 | 19.62 % / 16.94 % | 60.8 % / 61.4 % |

On batch 20, the 64M list cost only 1.06 pt (midterm App. B). So the list size does not explain most of the drop.

**Recrawl docs left before the deadline, by host type** (selectdb `recrawl.doc`, 11-15 04:00; types from each host's last 3 days). Source: `docs/issues/2026-11-15-recrawl-14day.md`.

| Host type | Hosts | Docs left | Share | Doable by the deadline (est.) |
|---|---|---|---|---|
| Refuse (401–406) | 20 | 1,024,528 | 46.3 % | 214,599 |
| WAF 202 page (ESPN) | 1 | 399,417 | 18.1 % | 21,960 |
| Serve pages | 6 | 398,980 | 18.0 % | 110,135 |
| 429 or 503 | 8 | 256,457 | 11.6 % | 35,370 |
| Other | 452 | 131,902 | 6.0 % | 52,666 |

## 8. Risks and asks

| Risk | Impact | Ask | Owner |
|---|---|---|---|
| #39 is still open, so batch 22 (11-16) may hold goto links again | The batch 22 rates and the ranking read break again | Merge #39 before 11-16 12:00, or run #42's rewrite on batch 22 | Metric team |
| The Metric writes ranked = 0, and the TA's OpenSearch node is empty | Search cannot count | Decide how the Metric reads ranked. Approve one build on that node after the batch 22 read | TA |
| #44 reads crawlerdb and metricdb every two weeks, and the `crawler` role cannot set `temp_file_limit` | No new list, and the on-list share keeps falling | Give #44 a standing approval. Confirm that exports may run without `temp_file_limit` | TA |
| After the first automatic swap, the new docs go out under `manual_first` | The normal crawl may fall again, as on 11-02 to 11-04 (23–31 % of its baseline) | Deploy #106 with an explicit policy before the 12-01 swap | TA, crawler team |
| 1.42M of the docs still to send sit on refusing hosts and ESPN | Real text stays near 71.6 % of the list | Review the bot user agent PR once I open it, then deploy it. I run `recrawl-requeue` after that | Crawler team, me |

## 9. Next week

1. Record the recrawl at its deadline (11-16 09:54): fetched and real text.
2. Check batch 22 for goto links, then read it once by `rank-r2/rule.md`. Keep #30's default, or go back to R0 by config.
3. Finish the crawlerdb lookup and rebuild on my experiment node with the four branches. Measure the batch 22 gain and the index size, then open one PR.
4. Commit the `temp_file_limit` fix to #44, and open the four #43 follow-up issues. Run the Host2 preflight with approval.
5. Push `fix/waf-bot-identity` and open a WebCrawler PR. Open the `recrawl-requeue` PR after that.

## 10. Links

| What | Where |
|---|---|
| Upstream PRs | NTU-CSIE5376/WebSearchEngine #22, #23, #30, #36, #43 (merged), #44 (open); WebCrawler #106 (merged) |
| Metric team | WebSearchEngine #42 (merged, batch 21 rewrite), #39 (open) |
| Issues opened | WebSearchEngine #40, #41 (follow-ups of the #36 review) |
| Local branches | `idxsel/text-index-fallback` → `-challenge-text` → `-url-words` → `-crawlerdb-text`; `idxsel/recrawl-requeue`; WebCrawler `fix/waf-bot-identity` |
| Design and runbook | WSE `IndexSelectionV2/docs/DESIGN.md` §11 (refresh), `RECRAWL.md`, `TEXT_INDEX.md` |
| Investigation | `docs/issues/2026-11-15-recrawl-14day.md` and its evidence folder |
| Live list | selectdb `:5445`, model run 3, 64M, live since 11-02 09:24; schema 0004 |
| Commits | WSE `3f6beaf` … `55669aa` (33, of which 5 squashed into #43); WebCrawler `6841461`, `5740d32` (local) |
