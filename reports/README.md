# Evaluation outputs

Every completed gate evaluation writes metrics.json. A passing run also writes predictions.csv and selection_lock.json.
A failed validation gate skips final-period diagnostics and preserves earlier outputs. Check the latest report before using the model.
The metrics report includes validation/final-period per-asset AP, equal-weight macro AP, same-row RV benchmark,
the fixed relative gate, label cutoffs, split row counts, candidate path/status, source/data hashes and versions.
In metrics.json, artifact is the filename within the configured model directory, or null when the gate fails. Older reports can contain an absolute path. Runtime callers of run_pipeline still receive the resolved model path. The saved settings describe the scientific run; the input manifest and checksums identify the data independently of their location.

selection_lock.json records the selected settings/predictors and validation gate before final-period diagnostics;
it is a per-run audit record, not an immutable release approval or experiment-tracking service.

predictions.csv begins with symbol and UTC open_time, followed by prediction and probability.
probability is an uncalibrated risk score; the estimator-default prediction is not an approved warning policy.
The final period has prior analytical exposure and must not guide tuning or be called an untouched holdout.
Generated reports are ignored by Git. Keep actual run measurements and limitations in the main README.
Grading coverage, JUnit, Pylint, complexity and secret-scan outputs also belong here and remain untracked.
Inspect the coverage JSON's percent_branches_covered field; the combined TOTAL is a different measure.

`open_time` identifies the final input candle, not the prediction decision time.
Decision time is that opening plus one minute; the 15-minute outcome matures 15 minutes after the decision.
Use symbol plus open_time to match a diagnostic prediction to its exact input window.
