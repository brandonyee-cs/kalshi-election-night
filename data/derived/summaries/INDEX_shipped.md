# Shipped summary files and items intentionally not shipped (amendment A14c)

Clip runs: `table1_clip0.01.csv` and `table1_clip0.0001.csv` are the current-code reruns (Brier cells equal row 1's); `*_shipped_stale_intervals.csv` are the earlier files from `scoring_civicapi_clip*/table1.csv`, kept for the record. The corrected cells are also in `data/derived/table1_paper_export.csv`.
Family: `family_tuned_multipliers.csv`, `count_weight_family.csv`. v1: `v1_table1_civicapi.csv` and `v1_table1_civicapi_allspreads.csv` (the 0.145 headline before amendment A1). Ridge: `ridge_check.csv`. Shares: `squared_deviation_share.csv`, `clip_arkansas_shares.csv`.

Not shipped on purpose: `data/derived/scoring_civicapi/snapshots.csv` and the other `snapshots.csv` files (they hold Kalshi prices; the price-display agreement is not signed). Raw data under `data/raw`, the `.parquet` series (gitignored), and the cached `scoring_civicapi_clip*_chk` directories (rerun with `run_scoring.py --clip X --tag _clipX_chk`).
