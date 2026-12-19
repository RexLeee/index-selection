# Pre-registration, 2026-12-11 17:15Z, written before any new arm was read on Dec 8

Questions:
1. What does the re-ranking give on the data each batch with an official RankCov was measured on?
2. Which change that lives in the bundle (no code change in `isel.ltr`) improves the Dec 15 model?

## Data states

| State | Keywords x index | Official formula RankCov |
|---|---|---|
| S1 | Dec 1 (b23) x r1201, the Dec 1 index rebuilt (`r1201/`) | head 761/7102, random 937/7779 |
| S2 | Dec 1 x old (`isel-text-20261207t173855567372z`) | none (formula there 764 / 936) |
| S3 | Dec 8 (b24) x r1208 (`isel-text-r1208-20261210t111832332180z`) | head 904/6802 |
| S4 | Dec 8 x old | head 744/6802 |
| S5 | Dec 8 x r1201 | none (a 22 h state of the 11-29 list) |

Never: Dec 1 keywords on r1208 (the 12-06 list was fitted on Dec 1's golden URLs). The 32 keywords
in both batches are left out of the training side whenever the other batch is tested. History
features use batches <= 21. Inlinks come from the 12-06 export, which is after Dec 1 and before
Dec 8; every Dec 1 result is also given without the link features (`hist`).

S1 is not exact: its text files and list are those of the Dec 1 build, its crawlerdb titles are
read on 12-12 and cut to the 22,051,616 the Dec 1 pull had found, best list rank first. Its
formula ranking is compared row by row with `work/rank/2026-12-01.ranked.parquet`; the gap is
reported next to every S1 number. If S1 cannot be built before 12-12 16:00Z, S2 stands in.

## Backtests

| Name | Train | Test |
|---|---|---|
| BT-24 (forward in time) | Dec 1 only: S1 (+ S2 as an arm) | S3, S4 |
| BT-23a | S1, 5 folds by keyword (crc32("f" + keyword) % 5), the fold's keywords on every state left out | S1 |
| BT-23b (backward in time) | Dec 8 only: S3 + S4 (+ S5 as an arm), without the 32 shared keywords | S1 |

There is no leak-free training data from before Dec 1, so Dec 1 has no forward backtest.

## Arms (bundle-level only; at most 40 adoptable configurations; arm 0, the placebo and
## arm 7 are references and do not count)

0. Current recipe: lambdarank, 31 leaves, 500 trees, lr 0.05, min_data_in_leaf 100, feature_fraction
   0.6, bagging 0.8/1, lambda_l2 5, truncation 100, 6 seeds summed, host cap 3, pools (1, 6) at 200.
   Label-shuffle placebo.
1. Unlogged earlier choices, rerun: rank_xendcg; 15 leaves / 250 trees / truncation 20.
2. lambdarank_truncation_level 10, 13, 20, 30, 50; graded labels from the Google position
   (1-3: 3, 4-6: 2, 7-10: 1); lambdarank_norm false.
3. Random search, 16 draws: num_leaves {15, 31, 63}, min_data_in_leaf {50, 100, 200, 400},
   feature_fraction {0.4, 0.6, 0.8}, lambda_l2 {1, 5, 20}, (lr, trees) {(0.05, 500), (0.03, 800),
   (0.1, 250)}. Seed of the draw: 20261211.
4. Seeds summed: 1, 3, 12.
5. Training sets: Dec 1 from S1, S2 or both; with or without S5; each keyword weighted by its
   golden candidates (amended 17:40Z, before any result: lambdarank already gives every keyword
   about the same pull, while RankCov counts URLs).
6. History: neighbours 20 / 100; min_similarity 0.05 / 0.2.
7. Drop one feature group and retrain (7 groups); for the record only, never adopted alone.
8. Pool depth 100, 300, 400 (S1 and S5 only, collected at 400).

A first screen on S2 (Dec 1 x old) runs while S1 is built; it only orders the work and
selects nothing. Screening uses BT-23a on S1 with 3 seeds. The best 3 configurations and arm 0 are then read once on
BT-24 and BT-23b with 6 seeds. Each result is RankCov by `ev.py` (own keyword top 10, host cap,
distinct canonical URL) with a keyword cluster bootstrap, 10,000 draws, 95 % interval.

## Adoption rule

A change replaces arm 0 in the Dec 15 bundle only if all hold:
- BT-23a delta > 0 for head and for random;
- BT-24 delta on S3 > 0;
- the lower bound of the pooled interval (BT-23a + BT-24 on S3) > 0;
- the largest feature drift on S3 (0 h) stays <= 0.6 sd;
- it changes no code in `isel.ltr`.
Otherwise F stays as it is (links 20261211-dd7b1395031e, hist 20261211-dbda12df8eeb).
The recipe is frozen at 2026-12-13 12:00Z at the latest.
