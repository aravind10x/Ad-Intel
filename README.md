# Lumiad Ad Intel

AI-powered creative intelligence for DTC outbound.

Lumiad Ad Intel turns public Meta ad creative into structured creative signals, brand-level pattern summaries, and outreach-ready observations. The goal is simple: help an operator go from "this brand is running ads" to "here's the creative angle worth referencing in outreach" without manual spreadsheet archaeology.

## What It Does

The pipeline is organized into four stages:

1. `ingest + normalize`
Fetch or load ad-library data and convert it into a consistent `AdRaw` schema.

2. `analyze`
Tag each ad for hook type, value props, format, UGC-style signals, tone, and other creative attributes.

3. `synthesize`
Aggregate ad-level patterns into brand summaries and outreach-ready insights.

4. `present`
Export machine-readable outputs such as JSON summaries, enriched CSVs, and a lightweight report.

## Quickstart

### Prerequisites

- Python 3.11+
- `conda`
- `uv`

### Install

```bash
conda create -n lumiad-adintel python=3.11 -y
conda activate lumiad-adintel
pip install uv
uv pip install -e ".[dev]"
```

## Demo Mode

The public-facing path is a fixture-backed demo that does not require any external API keys.

```bash
conda activate lumiad-adintel
adintel demo --output-dir demo_outputs/run
```

The demo will generate:

- brand summaries
- outreach insights
- an enriched CSV
- an operator-facing HTML report
- per-brand WIP inspect pages for raw-signal drill-down

Sanitized sample inputs live in `examples/demo/`.
Committed showcase outputs live in `examples/demo/outputs/`, including the generated `report.html` and inspect pages such as `inspect_northstar_fitness.html`.

## Live mode

Live mode uses real SearchAPI and Azure OpenAI credentials for end-to-end runs against current ad data.

- Copy `env.example` to `.env`
- Fill in your credentials
- Follow the workflow notes in [docs/LIVE_MODE.md](docs/LIVE_MODE.md)

## Verification

Run the public-surface and demo-focused checks:

```bash
conda run -n lumiad-adintel python -m pytest tests/test_public_repo_surface.py -v
conda run -n lumiad-adintel python -m pytest tests/test_cli_demo.py tests/test_reporting.py -v
conda run -n lumiad-adintel python -m pytest -v
```

## Repo Map

- `src/lumiad_adintel/`: core pipeline modules
- `examples/demo/`: sanitized sample inputs and showcase assets
- `docs/`: architecture, evaluation, and live workflow notes
- `tests/`: unit, contract, and integration tests

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [docs/EVALUATION.md](docs/EVALUATION.md)
- [docs/LIVE_MODE.md](docs/LIVE_MODE.md)
