# Manual Testing Guide

This is a quick smoke-test pass for the public showcase branch before merging it to `main`.

## Goal

Confirm that:

- the public demo works end to end
- the generated artifacts look polished enough for a public repo
- the docs and repo surface match the actual local workflow

## 1. Start from the showcase branch

```bash
git checkout codex-public-showcase-repo
```

Expected:

- branch switches cleanly
- `git status` is clean

## 2. Activate the intended environment

```bash
conda activate lumiad-adintel
python -m pip install -e ".[dev]"
```

Expected:

- install completes without errors
- the package points at this repo copy, not an older checkout

## 3. Run the public demo

```bash
python -m lumiad_adintel demo --output-dir /tmp/adintel_manual_smoke
```

Expected files:

- `/tmp/adintel_manual_smoke/brand_summaries.json`
- `/tmp/adintel_manual_smoke/brand_insights.json`
- `/tmp/adintel_manual_smoke/outreach.csv`
- `/tmp/adintel_manual_smoke/report.html`
- `/tmp/adintel_manual_smoke/inspect_northstar_fitness.html`
- `/tmp/adintel_manual_smoke/inspect_harbor_pine.html`

## 4. Open the generated report

Open:

- `/tmp/adintel_manual_smoke/report.html`

Quick checks:

- page loads with no broken styling
- top section includes `Cross-Brand Snapshot`
- both demo brands appear
- each brand shows `Operator Angle`, `Representative Creative Signals`, and an `Inspect Raw Signals` link
- the page feels presentable enough to screenshot for a public repo

## 5. Open one inspect page

Open:

- `/tmp/adintel_manual_smoke/inspect_northstar_fitness.html`

Quick checks:

- page links back to `report.html`
- it clearly reads as a WIP drill-down, not a broken page
- `Summary metrics`, `Dominant signals`, `Tagged ad sample`, and `Raw payload preview` all appear
- the page increases trust in how the main report was derived

## 6. Inspect the CSV output

Open:

- `/tmp/adintel_manual_smoke/outreach.csv`

Quick checks:

- two brand rows are present
- `personalization_line` is filled for both rows
- `insight_bullets`, `ad_sample_count`, `pct_ugc_style`, and `approx_catalog_coverage_pct` are populated
- the lines feel specific rather than generic

## 7. Spot-check the committed showcase assets

Open:

- `examples/demo/outputs/report.html`
- `examples/demo/outputs/inspect_northstar_fitness.html`
- `examples/demo/outputs/outreach.csv`

Quick checks:

- committed outputs match the overall quality of the freshly generated ones
- nothing looks stale or obviously inconsistent with the README

## 8. Verify the docs surface

Open:

- `README.md`
- `docs/ARCHITECTURE.md`
- `docs/EVALUATION.md`
- `docs/LIVE_MODE.md`

Quick checks:

- README quickstart matches what you just did
- demo mode and live mode are clearly separated
- there are no references to internal planning docs or phased private implementation notes

## 9. Run the final automated confidence pass

```bash
python -m pytest -v
```

Expected:

- suite passes
- skips are limited to tests that require live data or live credentials

## Pass / No-Pass

Pass this branch for merge if:

- the demo runs without surprises
- the report is visually solid
- the inspect page makes the provenance story more believable
- the CSV output feels credible
- the docs feel public-ready
- the test suite passes
