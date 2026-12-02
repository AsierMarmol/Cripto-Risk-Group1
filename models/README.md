# Model artifacts

A passing validation run writes `models/model.joblib`. The fitted pipeline and preprocessing are in the bundle alongside feature definitions, predictor order, training cutoffs and provenance. Its metadata records `gate_passed` and `uncalibrated`. Human approval and registry promotion are separate steps. Each passing local run replaces this file.

A rejected direct `python -m src.main` run writes metrics with `artifact: null` and skips the model write. For a training run, check the latest metrics and compare its `artifact_sha256` to the bundle before replay.

Only load trusted serialized artifacts. Git ignores generated bundles. After a fresh clone,
follow the training instructions to produce a local candidate, or use the W&B downloader with
`--alias v1` to install the exact classroom model. The downloader verifies the artifact checksum
and prints its concrete W&B version. Use `--output` to keep a local candidate alongside the download.
[Training](../README.md#run) · [Registry credentials and download](../README.md#tracking-and-registry)

Local verification on 10 November 2026 reloaded the real-data candidate in a fresh process with fitting disabled
and matched stored predictions using historical and REST timestamp units. On 2 December the team
selected the Linux-trained `crypto-volatility-model:v1` for the classroom replay release.
[Reviewed model decision](https://github.com/AsierMarmol/Cripto-Risk-Group1/pull/34)

To inspect a trusted artifact, call `bundle = utils.load_model(path)` after `from src import utils`.
The fitted sklearn pipeline is `bundle["model"]`; metadata is `bundle["metadata"]`.
For raw candles, use `infer.score_candles` with the saved bundle. [Runnable example and input schema](../data/inference/README.md)
