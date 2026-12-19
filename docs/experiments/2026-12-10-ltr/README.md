# Training code of the learned re-ranking (Dec 2026)

This is the code that trained the model behind RankCov on 2026-12-15 (WebSearchEngine #69). The main repository has the serving code (`isel.ltr`) and the hashes of these scripts. The scripts are unchanged copies, so `sha256sum ltr_data.py ltr_train.py` still matches `TEXT_INDEX.md`.

| File | What it does |
|---|---|
| `ltr_data.py` | Turns the saved candidates of Dec 1 and Dec 8 into `isel.ltr` features |
| `ltr_train.py` | Cross-validation, the Dec 8 read, and the first bundles |
| `fresh_train.py` | Tests if the model needs data from an index as fresh as the one it serves. Holds the feature lists that `f_retrain.py` uses |
| `f_retrain.py` | Trains the two bundles that Dec 15 used, and checks scores, top 10s and drift |
| `ev.py` | Counts RankCov as the rank job does, with a keyword bootstrap |
| `exp.py`, `bt.py` | The backtests and the 39 settings |
| `PREREG-1211.md` | The rules, written before the backtests (Chinese) |
| `BACKTEST-1212.md` | The results (Chinese) |

## Not included

- **Data.** The candidate pools, golden rows and saved features are too large for this repository. `data/` and `out/` in the scripts are folders next to them. Build the pools again with `isel.ltr.candidates` on the index of the golden day.
- **Models.** They are on Host2 in `work/ltr/`: `20261211-dd7b1395031e` (34 features) and `20261211-dbda12df8eeb` (32 features, no inlinks).

## Rules for the next training run

1. Train on a batch only if its list and index were made before the batch. Each refresh learns from all earlier golden batches, so a newer list knows the old answers.
2. Build the host history from earlier batches only.
3. Never rank a golden day with a model that was trained on it.

Pull request #70 in WebSearchEngine does these steps inside the rank service.
