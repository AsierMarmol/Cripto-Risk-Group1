# Original market data

Expected input: 54 Binance Spot monthly one-minute CSVs for BTCUSDT, ETHUSDT and SOLUSDT,
April 2025 through September 2026. Keep one subfolder per symbol. Preserve originals unchanged.

From the repository root, activate the project environment and configure your own DagsHub login.
The following command restores just the versioned inputs needed to train. [Setup](../../README.md#setup) · [DVC credentials and full download](../../README.md#get-the-data)

```sh
dvc pull data/raw/BTCUSDT.dvc data/raw/ETHUSDT.dvc data/raw/SOLUSDT.dvc
```

The October through December forward evaluation uses a separate snapshot in `data/evaluation/`.
Keep those files separate from the training inventory. [Forward evaluation](../../README.md#octoberdecember-forward-evaluation)

main.py reads config.yaml and passes the raw-data path and schema explicitly to the loader. ML_RAW_DIR can select an existing raw-data root
containing the three symbol subfolders; do not duplicate large datasets.
Historical timestamps are microseconds; REST timestamps are milliseconds. Normalize both to UTC candle opening times.
Validate filenames, dates, OHLCV, integer trade counts and candle duration. Missing minutes remain gaps;
reject affected input/target windows, and reject conflicting duplicates.

Git tracks this README and the three DVC pointers. DVC verifies the downloaded files against the hashes recorded for the checked-out revision.
