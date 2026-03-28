# Architecture

Lumiad Ad Intel is organized as a four-stage creative-intelligence pipeline:

1. `ingest + normalize`
Search provider responses and brand metadata are normalized into a consistent `AdRaw` representation.

2. `analyze`
Each ad is tagged with structured creative attributes such as hook type, value props, format, and UGC-style signals.

3. `synthesize`
Brand-level patterns are aggregated into summaries and converted into concise outreach-ready observations.

4. `present`
The system exports machine-readable outputs such as CSVs and demo artifacts that make the analysis inspectable.

The public showcase version of the repo adds a deterministic demo layer on top of these existing modules so reviewers can experience the pipeline without API keys.
