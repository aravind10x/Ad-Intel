This directory is reserved for committed showcase artifacts generated from the
fixture-backed demo path.

Expected outputs include:
- brand_summaries.json
- brand_insights.json
- outreach.csv
- report.html
- inspect_northstar_fitness.html
- inspect_harbor_pine.html

Regenerate them with:

  conda run -n lumiad-adintel python -m lumiad_adintel demo --output-dir examples/demo/outputs
