# Model artifacts

A passing validation run writes `models/model.joblib`. The fitted pipeline and preprocessing are in the bundle alongside feature definitions, predictor order, training cutoffs and provenance. Its metadata records `gate_passed` and `uncalibrated`. Human approval and registry promotion are separate steps. Each passing local run replaces this file.

A rejected run writes its metrics with `artifact: null` and leaves any existing bundle untouched. Check the latest report before using a bundle. On success, compare the SHA-256 in the report to the file before replay.

Only trusted serialized artifacts should be loaded. Generated models are ignored by Git.

Local verification on 10 November 2026 reloaded the real-data candidate in a fresh process with fitting disabled
and matched stored predictions using historical and REST timestamp units. On 2 December the team
selected the Linux-trained `crypto-volatility-model:v1` for the classroom replay release.
[Reviewed model decision](https://github.com/AsierMarmol/Cripto-Risk-Group1/pull/34)

To inspect a trusted artifact, call `bundle = utils.load_model(path)` after `from src import utils`.
The fitted sklearn pipeline is `bundle["model"]`; metadata is `bundle["metadata"]`.
For raw candles use `infer.score_candles` with the schema in `data/inference/README.md`;
do not pass raw OHLCV columns directly to the feature-based pipeline.
