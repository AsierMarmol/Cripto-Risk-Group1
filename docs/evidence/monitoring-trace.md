# Live prediction trace for v2.0.1

On 2 December 2026, the deployed API returned HTTP 200 for 20 requests and W&B recorded all 20 correlation IDs. Each request contained 60 consecutive Binance spot candles from a window after the forward evaluation cutoff. The monitoring check used seven BTC, seven ETH and six SOL windows sampled between 1 December at 14:16 UTC and 2 December at 20:37 UTC. The existing model scored each window in historical replay mode.

## Follow one BTC prediction

Search both the W&B table and the Render application logs for `d0be8b5e-ef4f-4120-a575-22436279110f`. The client received this ID in the `X-Correlation-ID` response header. In W&B, open row 2 of `inference_logs` in [sage-cosmos-4](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/jeyogs53).

| Observation | Value |
| --- | --- |
| Historical decision time | 1 December 2026 at 15:16 UTC, for BTCUSDT |
| Prediction | Uncalibrated 15-minute volatility risk score of 0.9113069409634074 |
| Client receipt | Fresh request 1, HTTP 200 |
| API release | `v2.0.1` at commit `53aac7c7903e588ed9554a224be2a81c86ff13d7` |
| Model in response and W&B row | `crypto-volatility-model:v1` |
| W&B record time | 2 December 2026 at 20:50:18.416599 UTC |
| Render response | 2 December 2026 at 20:50:18.418 UTC, HTTP 200 in 0.0952 seconds |

Render recorded the following application log entry.

```text
2026-12-02 20:50:18,418 INFO src.api: correlation_id=d0be8b5e-ef4f-4120-a575-22436279110f method=POST path=/predict status=200 latency_s=0.0952
```

## Account for the batch

The first W&B table contained one earlier prediction and fresh requests 1–19. The second table contained fresh request 20, an ETHUSDT prediction for 2 December at 20:38 UTC with correlation ID `e601e403-c521-4245-a813-cb12facfa93d`. Matching the two tables to the client receipts by ID, symbol, release commit and model version accounted for all 20 fresh requests. [First W&B table run](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/jeyogs53) · [Second W&B table run](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/xjqgj10o)

## Trace the served model to the training data

The traced run consumed the same `crypto-volatility-model:v1` artifact produced by training run `maixx649` (W&B artifact digest `8faf5e7a63ac38d2781350e6d39ba8e4`). Its training commit was `45601b17df0117bea8bee51ecd5675d55a3c34fb`. The run's `raw_data_md5` values match the three DVC directory pointers at that commit, with 18 monthly files per asset. [Producing training run](https://wandb.ai/asiermarmol-ie-university/crypto-volatility/runs/maixx649) · [Raw data pointers at the training commit](https://github.com/AsierMarmol/Cripto-Risk-Group1/tree/45601b17df0117bea8bee51ecd5675d55a3c34fb/data/raw)

| Asset | DVC directory hash |
| --- | --- |
| BTCUSDT | `b758bce3f16ece12c06e63f7002a55d9.dir` |
| ETHUSDT | `19700549dc3b530a9197e75abe9247b5.dir` |
| SOLUSDT | `e130ab1f1be7e88272b4bf8923c7b39b.dir` |
