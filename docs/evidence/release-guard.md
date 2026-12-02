# Release guard verification

The guard accepted a tag on `origin/main` and rejected a tag on a feature-only commit. It emitted the verified commit only for the accepted tag. The success path writes to the GitHub Actions step output file, so an empty console log is expected.

| Test tag | Tagged fixture commit | Reachable from fixture `origin/main` | Guard exit code |
|---|---|---|---:|
| `v0.0.1` | `ce6a7446f88a4a1ec0c26b0553e33a8380ab2d84` | Yes | **0** |
| `v0.0.2` | `9db485589c0b793cc54b068b2e00256114920bac` | No | **1** |

## Captured guard output

Each array contains the lines read from that stream or file. An empty array records zero lines.

### v0.0.1

```json
{
  "exit_code": 0,
  "stdout": [],
  "stderr": [],
  "GITHUB_OUTPUT": [
    "commit=ce6a7446f88a4a1ec0c26b0553e33a8380ab2d84"
  ]
}
```

### v0.0.2

```json
{
  "exit_code": 1,
  "stdout": [
    "::error::The release commit must already be on main"
  ],
  "stderr": [],
  "GITHUB_OUTPUT": []
}
```

## Source and test conditions

- Executed between 2026-12-02T12:37:01+00:00 and 2026-12-02T12:37:02+00:00 (UTC) using git version 2.55.0.windows.5 and GNU bash, version 5.3.15(2)-release (x86_64-pc-cygwin).
- Loaded the Bash body of step `jobs.verify.steps[id=tag]` directly from the committed YAML. GitHub returned the same workflow blob, `26223c5460f01b4130bee594d741e34446bf5215`, on both verified revisions. [Dev workflow](https://github.com/AsierMarmol/Cripto-Risk-Group1/blob/b8ec67a4b6c9790597ecd565ddf2c9a7883014c2/.github/workflows/release-guard.yml) · [Main workflow](https://github.com/AsierMarmol/Cripto-Risk-Group1/blob/161405532e0fa999414c36b76292b7ee1c321206/.github/workflows/release-guard.yml)
- SHA-256 of the extracted Bash script, including its final newline, was `492f77cb35d5c76a632c6756e42f18726d3eff83b75246acc22ea5e9931d89c2`. Each case ran that same script with `bash --noprofile --norc -e -o pipefail`.
- Initialized a temporary working repository and a local bare origin. Tagged the first commit on `main`, pushed `main` to that local origin and created a single child commit on `feature/guard-fixture`. Tagged the child without merging it. A separate `git merge-base --is-ancestor <tagged-commit> origin/main` returned 0 for the main tag and 1 for the feature tag.
- For both runs, `GITHUB_EVENT_NAME=release`, `GITHUB_REF=refs/tags/<test tag>` and `GITHUB_SHA` matched the tagged commit. A fresh, empty `GITHUB_OUTPUT` file captured each run. Both tag names matched the release version pattern, so ancestry was the deciding condition.
- The disposable repositories were removed after verification. Both tags and the origin were local to this test. Earlier testing is summarized in [PR #29](https://github.com/AsierMarmol/Cripto-Risk-Group1/pull/29).
