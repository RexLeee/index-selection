# Final Report — Index Infra: Every Step After the Crawl

**Author:** R14725023 李坤駿

## 1. Business impact

At the start of the semester, a page that we had crawled could still score 0. I built every step after the crawl: choose the pages, fetch their text, index them and rank them. On the last batch (Dec 15), **35.6 % of head and 32.5 % of random golden URLs are indexed. 19.9 % of head and 18.4 % of random golden URLs are in our top 10.**

### 1.1 Result

![Coverage by golden batch](2026-final-assets/fig1-coverage.png)

### 1.2 What I built, and what each part added

I built six modules. The numbers are the same as in the system figure in §2.1.

**1. Index selection** (§2.2)

- **Job:** choose the 64M pages that go into our index.
- **How:** a LightGBM model scores every crawled page (2.98B rows) with 45 features. The features use only facts from before the golden day.
- **Added:** the list holds less than 3 % of the crawled pages. But on the three golden days of December it held 79–85 % of the golden URLs that were crawled.

**2. Recrawl** (§2.3)

- **Job:** get the text of the listed pages.
- **How:** a client sends the list to the crawler team's bulk API. It keeps the text and drops the HTML.
- **Added:** 53M pages in the first 6 days. Before that, we had no page text to search.

**3. Text index** (§2.4)

- **Job:** make the 64M pages searchable in OpenSearch.
- **How:** a new index is built on the day before a golden day. A page without text gets the words of its URL, and its title from crawlerdb.
- **Added:** 64.0M searchable pages after a build of 2.9 hours. 30.5M of them had no text, and a search can still find them.

**4. Rank service** (§2.5)

- **Job:** rank our pages for every golden keyword, and write RankCov.
- **How:** the score is the text match multiplied by a factor for the page's place on the list. I call this score *the formula*.
- **Added:** the first RankCov, on Dec 1. Before that, the field was always 0. The formula raised the share of indexed golden pairs of Oct 16 in the top 10 from 15.0 % to 41.5 %. A pair is a keyword and one of its golden pages.

**5. Learned re-ranker** (§2.6)

- **Job:** put the pages that the search found in a better order.
- **How:** a model that learned from past Google results scores about 220 pages per keyword with 34 features.
- **Added:** +4.28 / +3.46 pt RankCov on Dec 15 (head / random) over the formula alone, on the same index and keywords.

**6. Automatic refresh** (§2.7)

- **Job:** make a new list before a golden day, with no manual step.
- **How:** one service runs 14 steps, from the export to the swap. After a crash it continues from the last finished step.
- **Added:** the list holds more of the crawled golden URLs: 61 % on Nov 1, and 85 % / 83 % on Dec 15 (head / random).

**Supporting work**

- The Metric now reads the real list ([#9](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/9)).
- A failed service sends a Discord message ([#68](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/68)).
- A delta service looks for pages that were fetched after the export. It runs as a dry run and changes no list ([#66](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/66)).

## 2. Technical description

### 2.1 The system

![System architecture](2026-final-assets/architecture.png)

- **Read it from left to right.** Module 6 runs module 1, which makes the list. Module 2 fetches the text. Modules 3 to 5 index it, rank it and write RankCov. The next sections explain the modules in the order of their numbers.
- **The Metric is the judge.** It also reads crawlerdb, to see if a golden URL was crawled. I do not change its rates. My rank service writes only the rank fields.
- **My services do not call each other.** They pass data through the databases and through files on Host2. So one service can stop, and the others continue.

### 2.2 Index selection

**It chooses the 64M crawled pages that are most likely to be golden URLs.**

```mermaid
flowchart LR
    A["2.98B<br/>crawled pages"] --> B["45 features<br/>for each page"] --> C["LightGBM model:<br/>one score per page"] --> D["Sort by score"] --> E["The list:<br/>the best 64M pages"]
```

**How the model works**

1. **It answers one question:** will this page be a golden URL in the next batch?
2. **LightGBM is a large set of small decision trees.** Each tree corrects the errors of the trees before it. The live model has 3,000 trees with up to 63 leaves each.
3. **It learns from the past.** The training data comes from 14 past batches. One row is one page before one golden day.
4. **It is trained again for each new list.** Then it scores every crawled page. The scoring takes about 19 hours.

**What the model learns from**

| | Golden pages (the answer is "yes") | Other pages (the answer is "no") |
|---|---|---|
| Which pages | The golden URLs of that batch, head and random, that were crawled at least 30 hours before it | Pages that were crawled by the same time, but are not golden in that batch |
| How many we use | Almost all of them | A random sample, about 1 in 1,000 |
| Rows | 29,918 | 16.08M |
| Weight | In each batch, head and random have the same total weight | Each row has the same weight |

**What the model reads about a page**

| Feature group | Count | Features | Gain |
|---|---|---|---|
| Host and domain | 10 | `lift_tld`, `lift_dkey`, `lift_host`, `lift_hp`: how often pages were golden before, compared with the average page. There are four levels: the ending (`.com`), the domain, the host, and the host with the first folder<br>`dem_dkey`, `dem_host`: how many past golden URLs the domain and the host had<br>`log_size_dkey`, `log_size_host`: how many crawled pages they have<br>`dkey_ext_share`: the share of the domain's pages that have a link from another website<br>`history_batches`: how many past batches these numbers use | 39.7&nbsp;% |
| The page's own history | 4 | `hist_decayed`: in how many past batches the page was golden. An older batch counts less (half after 90 days)<br>`hist_head`, `hist_random`: was it golden for a head keyword, or for a random keyword?<br>`hist_days_since`: days since the last batch in which it was golden | 27.0&nbsp;% |
| Links | 5 | `log_inlinks`: how many links to the page the crawler saw<br>`log_ext`, `has_ext`: how many of them are on other websites, and is there at least one?<br>`rel_inlinks`, `rel_ext`: the two counts compared with the average page of the same domain | 26.4&nbsp;% |
| Fetch facts | 12 | `title_null`, `title_len`: is the title missing, and how long is it?<br>`has_anchor`: does crawlerdb have the text of a link to the page?<br>`discovery_source_type`: how the crawler found the page (a link, a sitemap, or a seed)<br>`robots_bits`: does `robots.txt` allow the page?<br>`is_redirect`, `redirect_hop_count`: does it redirect, and how many times?<br>`has_json_ld`: does it have structured data (JSON-LD)?<br>`hreflang_count`: how many language versions it names<br>`has_last_modified`, `has_cache_control`: does the HTTP response have these headers?<br>`fetch_age_days`: how old the last fetch is | 3.9&nbsp;% |
| URL shape | 14 | `url_len`, `path_depth`: how long the URL is, and how many folders it has<br>`is_root`: is it the home page?<br>`has_query`, `n_params`: does it have a `?`, and how many parameters?<br>`path_long_number`, `path_date`: does the path have a number of 5 or more digits, or a date?<br>`path_marker`: which of 13 known words the path has, such as `/wiki/`, `/news` or `/video`<br>`ext_class`: the file type (none, HTML, PHP, ASP or JSP, PDF, other)<br>`is_https`: does it use HTTPS?<br>`sub_www`, `sub_mobile`, `sub_amp`: is it the `www`, mobile or AMP version?<br>`host_labels`: how many parts the host name has | 2.9&nbsp;% |

*Gain* is the share of the model's learning that comes from a group. I read it from the model behind the live list. The first three groups give 93 % of it. So the model mostly trusts pages that Google showed before, and pages that many others link to.

**How I prevent leaks**

A leak is a feature that already holds the answer. The model then looks good in a test, but it fails on a new batch.

1. **Three types of columns are forbidden.** If a feature list names one of them, the program stops ([`features.py:96`](https://github.com/NTU-CSIE5376/WebSearchEngine/blob/04c6bb84c659a7b36a5ef20a89bb40512aa53e83/IndexSelectionV2/src/isel/features.py#L96)).

| Type | Columns | Why it leaks |
|---|---|---|
| Golden marks | `source`, `url_score`, `url_score_updated_at`, `domain_score`, `discovered_from`, `parent_page_score`, `should_crawl` | The crawler's golden jobs set them, directly or through the parent page. For example, an old golden URL gets `source = 1` and a `url_score` of 3.0 |
| Times | `first_seen`, `last_scheduled`, `last_content_update` | They hold the state on the day of the export, not on the golden day. For example, `first_seen` can be the day when the crawler added a golden URL |
| Counters | `num_scheduled_90d`, `num_fetch_ok_90d`, `num_fetch_fail_90d`, `num_content_update_90d`, `num_consecutive_fail` | They count up to the day of the export, so they include fetches after the golden day |

2. **Each past batch has an as-of time: 30 hours before the batch was created.** The training data shows only what we knew at that time: the pages that were crawled by then, and the golden URLs of earlier batches. There is one limit: crawlerdb keeps only the newest link counts, so an old batch also sees later links.
3. **Golden pages and other pages are measured in the same way.** The numbers about a website come from a separate sample that is never used for training. Every other page adds itself to the count. So a feature cannot show from which group a page comes, and a test checks this.
4. **Each new list is checked before it goes live.** The sample predicts how many pages pass the score limit. If the real count is more than 6 standard deviations away, the job stops. For the Dec 15 list it was 0.5 away.

**Why this way**

- **Only crawled pages.** Last semester's list (V1) held 32M URLs, and 68 % of them had never been crawled.
- **Every page gets a score, not a sample.** Only then is the cut at 64M exact.

**Result**

**The list keeps about 4 of 5 crawled golden URLs, with less than 3 % of the crawled pages.** Since December, a new list is made for each golden day. This is the share of the crawled golden URLs that were on the list:

| Golden day | Head | Random |
|---|---|---|
| Dec 1 | 78.7 % (1,993 of 2,531) | 79.0 % (2,116 of 2,677) |
| Dec 8 | 82.1 % (2,131 of 2,597) | No random set |
| Dec 15 | 85.4 % (2,549 of 2,986) | 83.0 % (2,531 of 3,050) |

Each model was trained before its golden day, so it had never seen these answers. Dec 8 is the second measurement (§2.7).

### 2.3 Recrawl

**It fetches the listed pages again and keeps their text.**

```mermaid
flowchart LR
    A["Queue in selectdb:<br/>one row per page"] --> B["Job: up to<br/>10,000 URLs"] --> C["Crawler team's API<br/>fetches the HTML"] --> D["Extract the text,<br/>delete the HTML"] --> E["One Parquet file<br/>per job"]
```

**How it works**

1. **Best pages first.** One loop sends jobs from the queue. The website with the best page goes first. One job holds at most 240 pages of one website, and at most 64 jobs run at a time.
2. **The crawler sets the speed.** If a website answers "too many requests", my client leaves it alone for 10 minutes. If that happens again, the pause doubles, up to 6 hours.
3. **A second loop collects the finished jobs.** It extracts the title, the description, the body text and the language with the `resiliparse` library. Then it deletes the HTML through the API.
4. **A failed page is tried again later,** and the wait doubles each time. A page that refuses us (401, 402, 403) gets only two tries.
5. **A new list does not start from zero.** Text that we have stays. Only pages without a good fetch go to the queue.

**How the text is stored**

| What | Where | How |
|---|---|---|
| Page text | Files on Host2: `/data/isel/text/fetch_date=YYYYMMDD/` | One Parquet file per job (a compressed table file, zstd). One row per page: id, URL, fetch time, HTTP status, language, title, description, body. 42,388 files, 151 GB on Dec 19 |
| State of each page | selectdb, table `recrawl.doc` | One row per page: its place on the list, its state, the last fetch, and the time of the next try |
| HTML | Not stored | Deleted after the text is extracted |

**One id connects everything.** The id of a page is 64 bits of the MD5 hash of its normalized URL. The list, the text, the index and the golden check all use this id.

**Why this way**

- **We need a second fetch.** crawlerdb has titles but no page text, and the crawler deletes its HTML after 8 hours.
- **I use the crawler team's API.** I do not need my own fetcher, and one system controls the speed for each website.
- **I keep only the text.** The compressed text of the first 53M pages takes 74 GiB. Raw HTML for the planned 128M list needed an estimated 5–6 TB, and the host had about 2 TB free.

**Result**

- In the first 6 days it fetched 53.06M pages, and 44.26M of them had real text.
- On Dec 19, 56.7M of the 64.0M listed pages are fetched, and 46.6M have real text.

### 2.4 Text index

**It makes the 64M listed pages searchable.**

```mermaid
flowchart LR
    A["Join the list with<br/>the newest text"] --> B["Fill the pages<br/>without text"] --> C["Load all into<br/>a new index"] --> D["Check the<br/>document count"] --> E["Switch searches<br/>to the new index"]
```

**How it is built**

1. **[DuckDB](https://duckdb.org)** (a database engine that reads files directly) joins the list with the newest text of each page.
2. **A page without text still gets words.** They come from its URL, and from its title or link text in crawlerdb ([#49](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/49), [#50](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/50)).
3. **[OpenSearch](https://opensearch.org) 3.9.0 holds the index.** It is a search engine that is built on Lucene. For each word, it stores the pages that contain the word. It runs as one node with 8 shards (parts of the index).
4. **ICU splits the text into words.** This library knows many languages. It also removes accents and the difference between capital and small letters, so "São Paulo" and "sao paulo" match.

**What one document holds**

| Field | Where it comes from | Used for |
|---|---|---|
| `title`, `description`, `body` | The recrawl. A page without text gets its title from crawlerdb | Text match |
| `url_words` | The URL, split into words | Text match |
| `anchor` | Text of a link to the page, from crawlerdb. Only for pages without text | Text match |
| `sel_prior` | The page's place on the list | List factor (§2.5) |

**Why this way**

- **OpenSearch, not Typesense.** Typesense keeps the whole index in memory. I estimated 1.1–1.65 TB for the planned 128M pages, and Host2 had 268 GB available.
- **A new build each time.** Searches move to the new index only after its document count is checked. A failed build leaves the old index in place.

**Result**

- **The build for Dec 15** took 2.9 hours for 64.0M pages. 30.5M of them had no text: new pages on the list, or pages that the recrawl could not read. 30.0M of those got a title or link text from crawlerdb.

### 2.5 Rank: the formula

**It gives a page one score for a keyword: how well the text matches, multiplied by how good the page is.**

```text
score       = text match × list factor

text match  = the highest of these five BM25 scores:
              2 × title,  2 × URL words,  description,  body,  link text

list factor = 1 + 0.193 × ln(1 + 1,000,000,000 / place on the list)
```

- **BM25** is the standard text match score of search engines. It is high if the page contains the words of the keyword often, and if few other pages contain them.
- **Place on the list** comes from the selection model (§2.2). Place 1 is the best page.

| Place on the list | 1 | 10,000 | 1,000,000 | 64,000,000 |
|---|---|---|---|---|
| List factor | ×5.0 | ×3.2 | ×2.3 | ×1.5 |

**The steps for one keyword**

1. Compare the keyword with the text of all 64M pages.
2. Take the best text matches (about 4,500), and multiply their scores by the list factor.
3. Keep the 10 best pages, with at most 2 from one host.

**Example: "rio de janeiro" (Dec 15)**

| Page | Text match | Place on the list | List factor | Score |
|---|---|---|---|---|
| A page with the local time in Rio (timeanddate.de) | **24.5**, the best of all | 26,039,492 | ×1.71 | 41.8 |
| Wikipedia, "Rio de Janeiro" (golden) | 22.2 | 57,884 | ×2.88 | **64.1** → first place |

The table shows rounded values.

**Why this way**

- **Text alone is not enough.** With plain BM25, obscure pages won. Their median place on the list was 25.8M, and for golden pages it was 0.45M.
- **The factor touches only the best text matches.** When I applied it to every match, popular pages with a weak match took 40 % of the top 10.

**Result**

- The list factor and the weight for URL words raised the share of indexed golden pairs of Oct 16 in the top 10 from 15.0 % to **41.5 %** ([#30](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/30)).

### 2.6 Learned re-ranking ([#69](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/69))

**A model that learned from past Google results puts the found pages in a better order.** The method is *learning to rank* (LTR).

```mermaid
flowchart LR
    A["One keyword"] --> B["Two searches,<br/>200 pages each"] --> C["About 220 pages,<br/>34 features each"] --> D["6 LightGBM models:<br/>add up their scores"] --> E["Top 10, at most<br/>3 from one host"]
```

**How it works**

1. **Two searches find the candidates.** One stays close to the formula. The other gives a bigger bonus for a high place on the list, so it finds popular pages with a weaker text match.
2. **Each candidate gets 34 features.** The table below shows them.
3. **The model gives each candidate a new score.** It learned from Dec 1 and Dec 8: 855,655 pairs of a keyword and a page, and 5,884 of them were golden. For each keyword, it learned to put the golden pages above the others.

**What the model reads about a keyword and a page**

| Feature group | Count | Features | Gain |
|---|---|---|---|
| Text match | 10 | **Title, body and URL scores** (`bt`, `bb`, `bu`): the BM25 score of each one<br>**Best field score** (`tx`): the highest field score, as in §2.5<br>**Formula score** (`fb`): the best field score multiplied by the list factor, as in §2.5, but with 0.3 in place of 0.193<br>**Compared with the best page** (`n_bt`, `n_bb`, `n_bu`, `n_tx`, `n_fb`): each of the five scores above, divided by the highest one for this keyword. 1 means that this page is the best | 59.0&nbsp;% |
| Host history | 6 | **The host in the past** (`h_all`): for how many past keywords did Google show this host?<br>**The folder in the past** (`h_hp`): the same for the host with its first folder, such as `en.wikipedia.org/wiki`<br>**Same writing system** (`h_script`): how often did Google show the host for keywords in the same writing system, such as Latin or Japanese?<br>**Average position** (`h_pos`): the average place of the host in Google's results<br>**Similar keywords** (`h_knn`, `h_knn_hp`): how many of the 50 most similar past keywords showed the host, and the host with its first folder? A more similar keyword counts more | 18.0&nbsp;% |
| The page itself | 9 | **Place on the list** (`lp`): from the selection model (§2.2), on a log scale<br>**URL shape** (`url_len`, `depth`, `is_root`, `has_q`, `digits`): how long is the URL, and how many folders does it have? Is it the home page? Does it have a `?`, or a number of 5 or more digits?<br>**Title and keyword** (`same_script`): are they in the same writing system?<br>**Language** (`lang_share`, `en`): how many of the top 20 pages are in the language of this page, and is it English? | 9.0&nbsp;% |
| Keyword words | 7 | **Words found** (`cov_t`, `cov_u`): the share of the keyword's words that are in the title, and in the URL<br>**Whole keyword** (`ex_t`, `st_t`): does the title contain the whole keyword, and does it start with it?<br>**Length** (`len_t`, `ratio_t`, `ntok`): the length of the title, the length of the keyword divided by it, and the number of words in the keyword | 8.6&nbsp;% |
| Inlinks | 2 | **All links** (`lnin`): how many links to the page the crawler saw<br>**Links from other websites** (`lnext`): how many of them are on other websites<br>The counts come from the refresh export | 5.5&nbsp;% |

*Gain* means the same as in §2.2. I read it from the six models that ranked Dec 15.

**Why this way**

- **The formula had reached its limit.** On Dec 8 it put only 42 % of the listed golden pages in the top 10. About 90 variants of it gained 0.6 pt at most.
- **A model can learn what a formula cannot:** which websites Google shows for which keywords. This is the host history, the second largest group in the table.
- **Three rules protect an official number:**
  1. The service checks the hash of every model file.
  2. It refuses a model if the mean of any feature moved more than 0.75 training standard deviations. On Dec 15 the largest move was 0.23.
  3. If a model fails, the whole batch goes to the next model, and at last to the formula. One batch never mixes two scorers.

### 2.7 One golden batch, step by step

**Every step starts by itself, from two days before the golden day. No step needs a person.**

This is the schedule with my four open PRs. **On Dec 19, nobody has reviewed, merged or deployed them.** Their numbers come from replays and tests, and no golden day has used this code. The blue steps run today ([#44](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/44), [#48](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/48)).

![Schedule of one golden batch](2026-final-assets/fig4-schedule.png)

| When (UTC) | What happens | Who |
|---|---|---|
| **G−2** (Dec 30), 02:15 | Copy every crawled row from crawlerdb (8 h). Train the selection model (35 min). Score all pages (19 h) | Refresh |
| **G−1** (Dec 31), 03:00 | Train a new re-ranker on the past batches. Use it only if it passes the gate | Rank, #70 |
| About 06:10 | The new list goes live. Then the recrawl queue gets its new pages (5 h) | Refresh |
| 15:00 | Last moment for a new list (#72). Then get titles from crawlerdb for pages without text | Refresh, then rank |
| 17:30 to about 20:30 | Build the new text index | Rank |
| **G** (Jan 1), 00:05 to about 07:50 | Get the golden URLs from Google: the random keywords from 01:00, the head keywords from 07:00. Then measure crawled and indexed | Metric, #73 |
| About 07:55 | Rank all keywords: first with the formula, then with the learned model | Rank, #71 |
| About 08:10 | Check, and write RankCov. The dashboard shows it a few minutes later | Rank, #71 and #73 |
| 16:00 | Deadline. If a set is still not measured, a Discord message tells us | Rank, #71 |

"About" means that I took the duration from the Dec 15 run.

**How RankCov is written safely**

1. The index that was built for this day is fixed. indexCov and RankCov must describe the same list.
2. The counts and the list of the Metric must be the same as mine.
3. The job saves a snapshot of the golden rows before it writes.
4. One transaction locks the rows, compares them with the snapshot, and writes only the rank fields. If anything differs, it writes nothing. The database belongs to the Metric, and a missing number is better than a wrong one.

**What the four PRs change**

**RankCov comes about 8 hours earlier.** On Dec 15, the Metric had measured at 07:51, but RankCov was written at 16:24, and the dashboard showed it at 17:00. The ranking itself took only about 14 minutes. The rest was waiting, because the rank job started at a fixed time, 16:00. With the PRs, RankCov is written at about 08:10, and the dashboard shows it at about 08:15.

| PR | Problem | Change | Evidence |
|---|---|---|---|
| [#71](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/71) | Rank waits until 16:00 | Rank starts when the Metric has measured every set. 16:00 becomes the deadline | Replay of Dec 15 with saved search results: rank starts at 07:55, and the counts equal the official ones (1,420 / 1,431). A live run needs about 15 more minutes |
| [#72](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/72) | The December schedule is in a temporary file. The normal settings let a new list go live after the index build | The schedule moves into the normal settings, and the learned model stays on. A check refuses a swap time that is too late | The same replay, on #71, #72 and #70 together |
| [#73](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/73) | The Metric has no January dates. A retry of a failed phase picks other keywords | Adds Jan 1 and Jan 16, fixes the keyword order, and updates the dashboard at once | Simulated failure, target 40 keywords: a retry gave 48 before the fix and 40 after it |
| [#70](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/70) (draft) | The Dec 15 model was trained by hand. It knows only Dec 1 and Dec 8, so it gets old | Trains a new model before each golden day, and uses it only if it passes a gate | Trained on Dec 1, tested on Dec 8 (old list, no inlinks): +3.37 pt [+2.85, +3.89] over the formula. With shuffled labels: −9.53 pt |

**The gate in #70** has four conditions. The new model must beat the formula on the newest batch. Its mean gain over the last two batches must not be negative. A model with shuffled labels must fail. The new model must also not be clearly worse than the last accepted one (limit: 0.5 pt).

**Why this way**

- **Without a person.** A new list took 11 commands by hand, so the Nov 1 list was three weeks old. The Dec 1 and Dec 15 lists needed none.
- **A restart loses little.** Each output carries the stamp of its cycle. A step is done when its output has the right stamp, so a restart continues from the last finished step.
- **One short swap.** The new list loads into its own table. One transaction then renames the tables, so a reader sees the old list or the new one, never a mix.
- **A hard deadline at 15:00.** After it, the rank service prepares the index. It must use the same list that the Metric reads.

**Result**

- RankCov was written for all three golden days of December.
- **Dec 8 failed.** The selection step started more threads than its container allows, and [#67](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/67) fixed it. The batch was first measured on the old list (24.08 % indexed, 10.94 % ranked), and later again on the list that should have been live (31.33 % / 13.29 %). The figure in §1.1 shows the second measurement.
- **The list holds more of the crawled golden URLs.** §1.2 shows Nov 1 and Dec 15. Dec 1 was in between, with 79 %.
- **A fresh list matters.** It would have given Nov 1 +3.46 pt (head) and +1.88 pt (random) indexCov. The change from 128M to 64M pages cost about 1 pt more. Together they explain most of the head drop on Nov 1 (4.5 of 5.1 pt), but only half of the random drop (3.0 of 6.1 pt).

## 3. Project Archive

This section is for the student who takes over.

### 3.1 What runs now (Dec 19)

| Service | Host | Code | State |
|---|---|---|---|
| `refresh` | Host2 | `88edfa7` | Waits for the next golden day |
| `delta` | Host2 | `88edfa7` | Dry run only |
| `rank` | Host2 | `04c6bb8` | Learned model on |
| `recrawl-plan`, `recrawl-archive` | Host2 | `4e8020a` | Of 64.0M listed pages, 56.7M are fetched again for their text, and 46.6M have real text |
| `opensearch` | Host2 | 3.9.0 | 64.0M documents, 8 shards, 32 GB |
| `selectdb` | Host1 | – | The live list |
| Metric and metricdb | Host1 | `499e284` | Its schedule has only Dec 1, 8 and 15 |

`refresh`, `delta` and `rank` still load the December settings.

### 3.2 Where the code and the state are

| Flow | Main modules | Where it keeps its state | My merged PRs |
|---|---|---|---|
| Select, refresh, delta | `pull`, `features`, `model`, `score`, `manifest`, `publish`, `refresh`, `delta` | `work/refresh/outcomes/<G>.json`, `work/delta_state/<G>.json`; selectdb `model_runs` | 8, 10–16, 18, 23, 44, 64, 66, 67 |
| Recrawl | `recrawl`, `extract` | selectdb schema `recrawl`; text in `/data/isel/text` | 17, 25, 26, 36–38, 43 |
| Text index | `textindex`, `crawlerdbtext` | `work/text_index/build`, `work/text_index/pins` | 22, 30, 49, 50, 57, 59, 65 |
| Rank | `rankjob`, `ltr` | `work/rank/<G>.*`; models in `work/ltr/<bundle>` | 47, 48, 58, 63, 69 |
| Metric, URL keys, alerts | `Metric/`, `urlnorm`, `notify` | – | 9, 51, 56, 68 |

`<G>` is the golden day. [This search](https://github.com/NTU-CSIE5376/WebSearchEngine/pulls?q=is%3Apr+is%3Amerged+author%3ARexLeee) lists all 37 PRs.

- **Documents:** [`README.md`](https://github.com/NTU-CSIE5376/WebSearchEngine/blob/main/IndexSelectionV2/README.md) (setup and tests), [`DESIGN.md`](https://github.com/NTU-CSIE5376/WebSearchEngine/blob/main/IndexSelectionV2/docs/DESIGN.md) §11 (runbook) and [`TEXT_INDEX.md`](https://github.com/NTU-CSIE5376/WebSearchEngine/blob/main/IndexSelectionV2/docs/TEXT_INDEX.md) (index and rank).
- **Experiments:** [`2026-12-10-ltr`](../experiments/2026-12-10-ltr) has the training code of the Dec 15 model, the rules that I wrote before the backtests, and the full results (rules and results in Chinese). [`2026-12-18-final-numbers`](../experiments/2026-12-18-final-numbers) has the two scripts behind the Dec 15 gain in §1.2 and the search times in §4.2.
- **Schedule:** the table in §2.7.

**To add a golden day,** add it to `DATES` in `Metric/deploy/course/run_golden.py`. Its day of the month must also be in `guard.month_days` and `schedule.swap_freeze_days` of `isel.toml`. With #73, a test checks this.

### 3.3 Open work before January

The TA merges and deploys. I rebase #70. Each PR has the same list in its description.

| Step | What to do | Deadline (UTC) | If nobody does it |
|---|---|---|---|
| 1 | Merge #72, then #71. Rebase #70 and mark it ready. #73 can merge at any time | Before step 2 | The next steps cannot start |
| 2 | Build one image. Recreate `refresh`, `delta` and `rank` together, without the December file | Dec 30, 02:15 | Rank does not know Jan 16, so that batch gets no RankCov |
| 3 | With #70: run `isel ltr-backfill` for Dec 8 and for Dec 15. Then delete the pin of Dec 8, a file in `work/text_index/pins` that keeps its index on disk | Dec 31, 03:00 | Jan 1 uses the Dec 15 model. The build for Jan 1 (Dec 31, 17:30) then deletes the index of Dec 15 |
| 4 | Deploy the Metric with #73, and run `check-cron.sh` in it | Jan 1, 00:00 | No golden batch in January |
| 5 | Check that the search API has at least 4,020 searches left (`Metric/getQuota.py`) | Jan 1, 00:00 | The Jan 1 batch does not start |

- **Expect two alerts after step 2.** Both are about Dec 16, which the normal settings count as a golden day. They do not touch any data.
- **I closed [#61](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/61) and [#62](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/62).** #73 and #71 replace them.

## 4. Potential Projects

### 4.1 Search by meaning, not only by words

- **Now.** On the Nov 29 list, Dec 1 and Dec 8 have 5,817 pairs of a keyword and an indexed golden page. In **27.1 %** of them, neither of the two live searches finds the page, so no re-ranking can save it.
- **Idea.** Add a search by meaning (embeddings). Some pages share no word with the keyword: "öltanker" must find the page "Oil tanker". More text queries help little, because seven searches together still miss 21.5 %.
- **Limit.** I have not estimated the gain.

### 4.2 A new metric: search latency

The Metric asks if the answer is right. It does not ask if the answer is fast. The learned model made this gap important, because it is about 3 times slower than the formula.

**Baseline, measured on Dec 18 on the live 64M index:**

| One keyword | p50 | p95 | p99 | Max |
|---|---|---|---|---|
| Formula | 68 ms | 119 ms | 159 ms | 406 ms |
| Learned model, without inlinks | 197 ms | 323 ms | 354 ms | 565 ms |

- **Where the time goes** (learned model, p50): 109 ms for the two searches, 53 ms for the features and 31 ms for the model.
- **Long queries are slower** (formula, p50): 43 ms for 1 token, 64 ms for 2, 90 ms for 3–4, and 119 ms for 5 or more.
- **Method.** 300 random keywords of Dec 15, one at a time, on the search host. The formula's top 10 equals the formula list that rank saved on Dec 15, for 300 of 300 keywords.
- **Limits.** No network time and no parallel users. The official Dec 15 model also reads inlinks in bulk from an export file, so it cannot answer a live query yet.
- **Next steps.** (1) Save p50, p95 and p99 in each golden day's record. (2) Show them on the dashboard next to RankCov. (3) Put the inlinks in the index, and measure with parallel users.

### 4.3 Get the page text before the golden day

- **Now.** On Dec 15, 22.5 % of the golden pages on our list had no page text in the index. 45.7 % of them reached the top 10, against 58.5 % of the pages with text. Other differences between these pages also play a part.
- **Why.** Four days later, half of these pages (527 of 1,060) had text, so they only came too late. Another 42 % could not be fetched, or no longer exist.
- **Idea.** Fetch the most important pages of a new list first. For websites that refuse us, look for an allowed way together with the crawler team.
- **Limit.** Today the title does most of the work in the ranking. I estimated only about +0.15 pt RankCov if every page that we can reach had its text in time. The text is worth more after the search by meaning (§4.1) and the new re-ranker (§4.6).

### 4.4 Collect every link text of a page

- **Now.** The text of a link (*anchor text*) tells how other websites describe a page. The crawler keeps only the first one for each page.
- **Why.** 67 % of the golden pages on our list have a link from another website. For all candidate pages, it is 27 %.
- **Idea.** For each listed page, collect the link texts and count how many websites use each one. Leave out menu texts and links inside the same website. The recrawl already reads the HTML, so it can start without a change in the crawler.
- **Limit.** A test with one link text per page gave +0.13 pt [−0.03, +0.29], so there is no clear gain yet. The old link texts are gone. The collection must run for some weeks before a fair test.

### 4.5 Switch on the delta list

- **Now.** Delta adds the pages of the last day to the list ([#66](https://github.com/NTU-CSIE5376/WebSearchEngine/pull/66)). It has never changed a live list. On Dec 7 it refused to run, because the new list had failed. On Dec 14 a dry run scanned 45.4M pages and chose 1.62M.
- **Why.** On Dec 1, 1,117 crawled golden rows were not on the list (a page in both sets can count twice). 27 % of them were fetched too late for the list. Another 67 % scored too low, and those need a better model.
- **Estimate.** +0.20 to +0.28 pt RankCov.
- **First step.** #72 turns delta off. Set `delta.mode = "dry_run"` again, and compare one run with the official result before you let it publish.

### 4.6 A re-ranker that understands the text

- **Now.** The learned re-ranker (§2.6) gets 34 numbers about a keyword and a page, for example how many words of the keyword are in the title. It counts words, but it does not know what they mean.
- **Idea.** Add a small language model that reads the keyword and the text of the page together, and gives one score: how well does this page answer the keyword? This type of model is called a *cross-encoder*. Its score becomes one more feature of the re-ranker. The two searches and the safety rules stay the same.
- **First evidence.** A small ready-made model, without training on our data, gave +0.31 pt in a backtest. Training on past golden batches may give more.
- **Still open.** Which model to use, how much of the page it reads, and how many of the 220 candidates it scores. I would decide with one experiment that compares the gain with the extra search time (§4.2).
- **Limit.** Our hosts have no GPU. So the model must be small, or it must read only the best candidates.

## 5. Reflection

### 5.1 Let the experiment data speak

Every change needs an experiment that shows which version is better. Qualitative study tells me what to try, but only numbers show what a change is worth. An architect decides for a team, and numbers let the team trust the decision.

### 5.2 Think about the architecture first, not about the next hotfix

A hotfix repairs one place. A good change also makes the system easier to run for a long time. Without this, we only put one layer on top of another.

### 5.3 Choose the hard problem, because it makes you grow

Easy work repeats what I already know. A hard problem shows me what I cannot do yet, and that is where I grow.

## 6. Feedback

### For the course

- **What worked.** A real system with an official number every two weeks is the best part. I could not argue with the number, so I had to find the real cause. The weekly questions about evidence changed how I work.
- **Deployment goes through one person.** The TA reviewed and deployed almost everything, quickly and carefully. With fixed golden days, one busy evening can still cost a batch. Two deploy slots per week, or a second person with access, would lower that risk.

### For the next students

1. **Make sure that you have the basic skills.** The course gives you a real system, and it does not wait until you have learned them.
2. **Make sure that you can commit a lot of time to this course.** The system runs every day, and the golden days do not move.
3. **Stay active, and keep learning.** Do not wait for a task. Read the code, ask questions early, and propose the next step yourself.
