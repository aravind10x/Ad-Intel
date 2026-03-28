import sys
from pathlib import Path


src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))


from lumiad_adintel.reporting import render_brand_inspect_report, render_demo_report


def test_render_demo_report_contains_evidence_sections_and_inspect_links():
    html = render_demo_report(
        summaries={
            "demo": {
                "brand_name": "Demo Brand",
                "brand_id": "demo",
                "period_start": "2026-01-01",
                "period_end": "2026-03-01",
                "num_ads_sampled": 12,
                "num_active_ads": 6,
                "pct_video": 0.7,
                "pct_ugc_style": 0.4,
                "pct_with_human_on_screen": 0.5,
                "approx_catalog_coverage_pct": 0.3,
                "dominant_hook_types": [
                    {"hook_type": "feature_first", "share": 0.5},
                    {"hook_type": "social_proof", "share": 0.3},
                ],
                "dominant_value_props": [
                    {"value_prop": "performance", "share": 0.6},
                    {"value_prop": "trust", "share": 0.2},
                ],
            }
        },
        insights={
            "demo": {
                "personalization_line": "Test outreach line",
                "insight_bullets": ["- One", "- Two"],
            }
        },
        csv_rows=[{"Brand": "Demo Brand", "personalization_line": "Test outreach line"}],
        tagged_ads_by_brand={
            "demo": [
                {
                    "ad_id": "demo_001",
                    "creative_format": "video",
                    "is_ugc_style": True,
                    "hook_type": "feature_first",
                    "primary_value_prop": "performance",
                    "emotional_tone": "trust",
                    "product_category": "smart trainer",
                    "headline": "Train hard in half the space",
                    "body_text_excerpt": "Creator-led setup walkthrough makes the compact footprint feel real.",
                    "why_it_matters": "Pairs the compact-space claim with visible creator proof.",
                }
            ]
        },
    )

    assert "Cross-Brand Snapshot" in html
    assert "Operator Angle" in html
    assert "Representative Creative Signals" in html
    assert "Inspect Raw Signals" in html
    assert "inspect_demo.html" in html
    assert "Demo Brand" in html


def test_render_brand_inspect_report_contains_wip_drilldown_content():
    html = render_brand_inspect_report(
        brand_id="demo",
        summary={
            "brand_name": "Demo Brand",
            "period_start": "2026-01-01",
            "period_end": "2026-03-01",
            "num_ads_sampled": 12,
            "num_active_ads": 6,
            "pct_video": 0.7,
            "pct_ugc_style": 0.4,
            "pct_with_human_on_screen": 0.5,
            "approx_catalog_coverage_pct": 0.3,
            "dominant_hook_types": [{"hook_type": "feature_first", "share": 0.5}],
            "dominant_value_props": [{"value_prop": "performance", "share": 0.6}],
        },
        insight={
            "personalization_line": "Test outreach line",
            "insight_bullets": ["- One", "- Two"],
        },
        csv_row={
            "Brand": "Demo Brand",
            "personalization_line": "Test outreach line",
            "ad_sample_count": "12",
            "pct_ugc_style": "0.4",
            "approx_catalog_coverage_pct": "0.3",
        },
        tagged_ads=[
            {
                "ad_id": "demo_001",
                "creative_format": "video",
                "is_ugc_style": True,
                "hook_type": "feature_first",
                "primary_value_prop": "performance",
                "emotional_tone": "trust",
                "product_category": "smart trainer",
                "headline": "Train hard in half the space",
                "body_text_excerpt": "Creator-led setup walkthrough makes the compact footprint feel real.",
                "why_it_matters": "Pairs the compact-space claim with visible creator proof.",
            }
        ],
    )

    assert "Inspect Raw Signals" in html
    assert "WIP drill-down" in html
    assert "Tagged ad sample" in html
    assert "Test outreach line" in html
    assert "demo_001" in html
