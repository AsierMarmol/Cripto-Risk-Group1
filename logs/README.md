# Pipeline logs

The CLI writes progress and the validation decision to the console and appends to `logs/pipeline.log`. Configure the level and file in `config.yaml`. Generated logs are ignored by Git.

For a deployed prediction, search the Render service's application logs for the
`X-Correlation-ID` from the HTTP response. The matching line gives the request path,
HTTP status and latency. Follow the same ID in the W&B table to confirm a monitoring upload.
[Worked prediction trace](../docs/evidence/monitoring-trace.md)
