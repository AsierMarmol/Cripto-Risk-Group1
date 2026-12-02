# Release recovery rehearsal

## Rollback to v2.0.0

On December 2, 2026, the team exercised the manual deployment workflow after tracing a live prediction on `v2.0.1`. GitHub Actions redeployed the previously published `v2.0.0` image. The deploy job completed at 21:00:29 UTC and passed its live health and sample prediction check. [Workflow run 4](https://github.com/AsierMarmol/Cripto-Risk-Group1/actions/runs/46969336126) · [Deploy job](https://github.com/AsierMarmol/Cripto-Risk-Group1/actions/runs/46969336126/job/143779335871)

| Verification | Observed value |
| --- | --- |
| Published GHCR tag | `ghcr.io/asiermarmol/cripto-risk-group1:2.0.0` |
| Registry manifest digest | `sha256:22d3e29ebe980bd96cdf1e0815f008cc85f95c70e53b03c25d195ce47553176e` |
| Health observation | December 2, 2026 at 21:01:49 UTC |
| Health response | `status=ok`, `model_loaded=true` |
| Running release commit | `161405532e0fa999414c36b76292b7ee1c321206` |
| Running model | `crypto-volatility-model:v1` |

## Roll-forward to v2.0.1

On December 2, 2026, the team restored the published monitoring release with the same manual deployment workflow. The deploy job completed at 21:05:02 UTC. Its live release and sample prediction check passed. [Workflow run 5](https://github.com/AsierMarmol/Cripto-Risk-Group1/actions/runs/46970110867) · [Deploy job](https://github.com/AsierMarmol/Cripto-Risk-Group1/actions/runs/46970110867/job/143782242093)

| Verification | Observed value |
| --- | --- |
| Published GHCR tag | `ghcr.io/asiermarmol/cripto-risk-group1:2.0.1` |
| Registry manifest digest | `sha256:30330550f5b42f5c6568ddd21bc9cca8997b3828e2e85124f147b9114bfefd9c` |
| Health observation | December 2, 2026 at 21:06:37 UTC |
| Health response | `status=ok`, `model_loaded=true` |
| Running release commit | `53aac7c7903e588ed9554a224be2a81c86ff13d7` |
| Running model | `crypto-volatility-model:v1` |
