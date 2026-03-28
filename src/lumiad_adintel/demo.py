"""Fixture-backed demo helpers for the public showcase repo."""

import csv
import json
from pathlib import Path

from lumiad_adintel.generate_outreach_csv import generate_outreach_csv
from lumiad_adintel.reporting import (
    inspect_report_filename,
    render_brand_inspect_report,
    render_demo_report,
)

def _repo_root() -> Path:
    """Return the repository root from the installed package path."""
    return Path(__file__).resolve().parents[2]


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, indent=2))


def _load_demo_json(name: str) -> dict:
    inputs_dir = _repo_root() / "examples" / "demo" / "inputs"
    return json.loads((inputs_dir / name).read_text())


def run_demo(output_dir: Path) -> None:
    """Generate demo outputs without external dependencies."""
    output_dir.mkdir(parents=True, exist_ok=True)

    demo_summaries = _load_demo_json("brand_summaries.json")
    demo_insights = _load_demo_json("brand_insights.json")
    demo_tagged_ads = _load_demo_json("tagged_ads.json")

    summaries_path = output_dir / "brand_summaries.json"
    insights_path = output_dir / "brand_insights.json"
    outreach_path = output_dir / "outreach.csv"
    report_path = output_dir / "report.html"

    _write_json(summaries_path, demo_summaries)
    _write_json(insights_path, demo_insights)

    input_csv = _repo_root() / "examples" / "demo" / "brands_sample.csv"
    generate_outreach_csv(
        input_csv=input_csv,
        insights_json=insights_path,
        summaries_json=summaries_path,
        output_csv=outreach_path,
    )

    with outreach_path.open(newline="", encoding="utf-8") as handle:
        csv_rows = list(csv.DictReader(handle))

    report_path.write_text(
        render_demo_report(
            summaries=demo_summaries,
            insights=demo_insights,
            csv_rows=csv_rows,
            tagged_ads_by_brand=demo_tagged_ads,
        ),
        encoding="utf-8",
    )

    csv_rows_by_brand = {row.get("Brand", ""): row for row in csv_rows}
    for brand_id, summary in demo_summaries.items():
        brand_name = summary.get("brand_name", brand_id.replace("_", " ").title())
        inspect_path = output_dir / inspect_report_filename(brand_id)
        inspect_path.write_text(
            render_brand_inspect_report(
                brand_id=brand_id,
                summary=summary,
                insight=demo_insights.get(brand_id, {}),
                csv_row=csv_rows_by_brand.get(brand_name, {}),
                tagged_ads=demo_tagged_ads.get(brand_id, []),
            ),
            encoding="utf-8",
        )
