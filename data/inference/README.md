# Inference inputs

The batch pipeline produces historical diagnostic predictions. For a single historical window,
use `src.infer.score_candles` locally or send the committed JSON sample to the released
`POST /predict` endpoint. The HTTP API takes the symbol once and expects 60 ISO-timestamped candles.
The table below describes the local DataFrame interface. [HTTP example and contract](../../README.md#api)

## Public raw-candle contract

Supply a pandas DataFrame with exactly 60 completed consecutive one-minute candles for one asset:

| Column | Required value |
| --- | --- |
| symbol | The same nonmissing BTCUSDT, ETHUSDT or SOLUSDT on every row |
| open_time | Candle opening time: integer microseconds/milliseconds or timezone-aware datetimes; UTC minute boundaries |
| open, high, low, close | Finite positive prices with low/high consistent with open and close |
| volume | Finite nonnegative base volume |
| trades | Finite nonnegative integer trade count |

The historical loader calls the trade-count field `trade_count`; rename it to `trades` for this raw contract.
Order rows by opening time, with no duplicate or missing minutes. Missing symbols, incomplete or invalid windows,
naive timestamps and unsupported assets raise an error.
`as_of` must explicitly declare a timezone and be at or after the final input candle closes.
Choose `unit="us"` for historical integers or `unit="ms"` for REST integers; datetimes must include a timezone.

To reproduce a local prediction, first train or fetch a trusted bundle at `models/model.joblib`.
Run this example from the repository root with the project environment active. It reads the same BTC window used by the HTTP smoke test. [Training](../../README.md#run) · [Released model download](../../README.md#tracking-and-registry)

```python
import json
from pathlib import Path

import pandas as pd

from src import infer

sample = json.loads(Path("scripts/sample_request.json").read_text(encoding="utf-8"))
window = pd.DataFrame(sample["candles"]).assign(symbol=sample["symbol"])
window["open_time"] = pd.to_datetime(window["open_time"], utc=True)
score = infer.score_candles(
    window,
    Path("models/model.joblib"),
    as_of=window["open_time"].iloc[-1] + pd.Timedelta(minutes=1),
)
print(score["symbol"], score["decision_time"], score["risk_score"])
```

The result contains symbol, risk_score, decision_time, model_version, horizon_minutes, mode, status,
calibration_status and approval_status. risk_score is uncalibrated; replay does not approve an artifact for live use.
The released API serves historical replay. Operational alerts require a separate calibration,
approval and freshness policy. [Model card](../../README.md#model-card)

Demo rows may overlap training and the final period has prior exposure: neither is independent confirmation.
Input datasets stay outside Git. Final automated checks cover the public contract and its negative cases.
