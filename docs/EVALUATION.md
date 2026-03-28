# Evaluation

This repo now has two complementary verification layers.

## 1. Public showcase verification

These checks are designed around the first-time reviewer experience:

- `tests/test_public_repo_surface.py`
  Confirms that the repo exposes the expected public assets, docs, sample data, and CI configuration.

- `tests/test_cli_demo.py`
  Confirms that the fixture-backed demo can run end to end and emit concrete artifacts.

- `tests/test_reporting.py`
  Confirms that the generated HTML report contains the core storytelling sections reviewers should see.

## 2. Core logic verification

These existing tests help verify the underlying pipeline logic:

- `tests/test_models.py`
- `tests/test_aggregation.py`
- `tests/test_generate_outreach_csv.py`

These cover schema behavior, aggregation math, and enriched CSV generation.

## Local commands

Recommended validation pass:

```bash
conda run -n lumiad-adintel python -m pytest \
  tests/test_public_repo_surface.py \
  tests/test_cli_demo.py \
  tests/test_reporting.py \
  tests/test_models.py \
  tests/test_aggregation.py \
  tests/test_generate_outreach_csv.py \
  -v
```

Full suite:

```bash
conda run -n lumiad-adintel python -m pytest -v
```

The current baseline in the intended environment is a fully passing suite with a set of expected skips for tests that require live data or live model credentials.

## Manual review

The public demo is deterministic, but there are still qualitative checks that matter:

- Does the generated report feel legible and impressive at a glance?
- Do the outreach lines feel grounded in visible creative patterns rather than generic praise?
- Are all committed sample assets clearly sanitized?
- Does the README match the actual local workflow?

## Current boundaries

- The public demo uses fixture-backed inputs rather than live APIs.
- Live mode still requires human judgment before using generated outputs operationally.
- Any future public screenshot or GIF should be regenerated from the committed demo path so docs and artifacts stay aligned.
