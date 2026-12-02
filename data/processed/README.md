# Processed data

The integrated pipeline writes clean.csv here after the validation quality gate passes,
using paths from config.yaml. Rows identify an asset and UTC candle opening time.
On a fresh clone, authenticate to DagsHub, run `dvc pull` to restore the inputs and then
`dvc repro` from the repository root. DVC records the fingerprint of `clean.csv` with
`cache: false`, so the pipeline generates this file locally. [Data setup](../../README.md#get-the-data) · [Pipeline commands](../../README.md#run)
The local run on 10 November 2026 wrote 2,367,360 clean candles. These are not feature rows or labelled splits.

clean.csv contains cleaned source candles; labels, feature eligibility and split membership are derived later.
Use the metrics report for eligible split counts rather than treating every clean candle as a training sample.
