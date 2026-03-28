"""Helpers for rendering public demo artifacts."""

from __future__ import annotations

import json
from datetime import date
from html import escape


_GENERIC_BUCKETS = {"other", "unknown", "n/a", "na"}

_LABEL_MAP = {
    "problem_agitate_solution": "Problem-agitate-solution",
    "feature_first": "Feature-first",
    "social_proof": "Social proof",
    "video": "Video",
    "image": "Static image",
    "carousel": "Carousel",
    "ugc_style": "Creator-led",
    "creator_led": "Creator-led",
}


def inspect_report_filename(brand_id: str) -> str:
    """Return the fixture inspect filename for a brand."""
    return f"inspect_{brand_id}.html"


def _fmt_pct(value: float | str | None) -> str:
    if value in (None, ""):
        return "n/a"

    try:
        return f"{float(value) * 100:.0f}%"
    except (TypeError, ValueError):
        return escape(str(value))


def _fmt_label(value: object) -> str:
    if value in (None, ""):
        return "n/a"

    raw = str(value).strip()
    normalized = raw.lower().replace(" ", "_")
    if normalized in _LABEL_MAP:
        return _LABEL_MAP[normalized]

    pretty = raw.replace("_", " ").strip()
    pretty = pretty.title()
    return pretty.replace("Ugc", "UGC")


def _format_period(summary: dict) -> str:
    start = summary.get("period_start")
    end = summary.get("period_end")
    if not start and not end:
        return "Fixture-backed sample"

    def _fmt_one(value: str | None) -> str:
        if not value:
            return "Unknown"
        try:
            return date.fromisoformat(value).strftime("%b %d, %Y")
        except ValueError:
            return value

    if start and end:
        return f"{_fmt_one(start)} to {_fmt_one(end)}"

    return _fmt_one(start or end)


def _first_ranked_label(items: list[dict], label_key: str) -> str:
    filtered = _filtered_ranked_items(items, label_key)
    if not filtered:
        return "n/a"
    return _fmt_label(filtered[0].get(label_key))


def _filtered_ranked_items(items: list[dict], label_key: str) -> list[dict]:
    filtered = [
        item
        for item in items
        if str(item.get(label_key, "")).strip().lower().replace("_", " ") not in _GENERIC_BUCKETS
    ]
    return filtered or items


def _render_ranked_items(items: list[dict], label_key: str) -> str:
    ranked_items = _filtered_ranked_items(items, label_key)
    if not ranked_items:
        return "<li class=\"empty-state\">No dominant signals yet.</li>"

    rendered = []
    for item in ranked_items[:3]:
        label = escape(_fmt_label(item.get(label_key)))
        share = _fmt_pct(item.get("share"))
        rendered.append(f"<li><span>{label}</span><strong>{share}</strong></li>")
    return "".join(rendered)


def _render_metric_rows(summary: dict, csv_row: dict | None = None) -> str:
    csv_row = csv_row or {}
    rows = [
        ("Observed window", _format_period(summary)),
        ("Ads sampled", str(summary.get("num_ads_sampled", csv_row.get("ad_sample_count", "n/a")))),
        ("Active ads", str(summary.get("num_active_ads", "n/a"))),
        ("Video share", _fmt_pct(summary.get("pct_video"))),
        ("Creator-led share", _fmt_pct(summary.get("pct_ugc_style", csv_row.get("pct_ugc_style")))),
        (
            "Catalog-style coverage",
            _fmt_pct(summary.get("approx_catalog_coverage_pct", csv_row.get("approx_catalog_coverage_pct"))),
        ),
        ("People on screen", _fmt_pct(summary.get("pct_with_human_on_screen"))),
    ]

    return "".join(
        f"<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>"
        for label, value in rows
    )


def _render_signal_chips(tagged_ad: dict) -> str:
    chips = [f"Format: {_fmt_label(tagged_ad.get('creative_format'))}"]
    if tagged_ad.get("is_ugc_style"):
        chips.append("Execution: Creator-led")
    else:
        chips.append("Execution: Brand-led")
    chips.append(f"Hook: {_fmt_label(tagged_ad.get('hook_type'))}")
    chips.append(f"Value: {_fmt_label(tagged_ad.get('primary_value_prop'))}")

    return "".join(f"<li>{escape(chip)}</li>" for chip in chips)


def _render_evidence_cards(tagged_ads: list[dict]) -> str:
    if not tagged_ads:
        return """
        <article class="evidence-card empty-card">
          <p class="sample-meta">No representative samples were included in the current fixture set.</p>
        </article>
        """

    cards = []
    for tagged_ad in tagged_ads[:2]:
        title = tagged_ad.get("headline") or _fmt_label(tagged_ad.get("product_category"))
        excerpt = tagged_ad.get("body_text_excerpt") or "Copy excerpt omitted in the current fixture set."
        why_it_matters = tagged_ad.get("why_it_matters") or "Representative tagged sample for this brand."
        sample_meta = tagged_ad.get("source_note") or f"Fixture sample {tagged_ad.get('ad_id', 'unknown')}"
        cards.append(
            f"""
            <article class="evidence-card">
              <div class="evidence-card-top">
                <p class="sample-meta">{escape(sample_meta)}</p>
                <ul class="chip-list">{_render_signal_chips(tagged_ad)}</ul>
              </div>
              <h4>{escape(str(title))}</h4>
              <p class="sample-copy">{escape(str(excerpt))}</p>
              <p class="sample-why"><span>Why it matters</span>{escape(str(why_it_matters))}</p>
            </article>
            """
        )
    return "".join(cards)


def _render_snapshot_rows(summaries: dict, insights: dict, csv_rows_by_brand: dict[str, dict]) -> str:
    rows = []
    for brand_id, summary in summaries.items():
        brand_name = summary.get("brand_name", brand_id.replace("_", " ").title())
        row = csv_rows_by_brand.get(brand_name, {})
        insight = insights.get(brand_id, {})
        personalization_line = row.get("personalization_line") or insight.get("personalization_line", "n/a")
        inspect_href = inspect_report_filename(brand_id)

        rows.append(
            f"""
            <tr>
              <td>{escape(brand_name)}</td>
              <td>{escape(personalization_line)}</td>
              <td>{escape(str(summary.get("num_ads_sampled", "n/a")))}</td>
              <td>{escape(_fmt_pct(summary.get("pct_ugc_style")))}</td>
              <td>{escape(_first_ranked_label(summary.get("dominant_hook_types", []), "hook_type"))}</td>
              <td><a href="{escape(inspect_href)}">Inspect</a></td>
            </tr>
            """
        )
    return "".join(rows)


def _render_brand_section(
    brand_id: str,
    summary: dict,
    insight: dict,
    csv_row: dict,
    tagged_ads: list[dict],
) -> str:
    brand_name = summary.get("brand_name", brand_id.replace("_", " ").title())
    personalization_line = csv_row.get("personalization_line") or insight.get(
        "personalization_line",
        "",
    )
    bullets = insight.get("insight_bullets", [])
    if bullets:
        bullet_html = "".join(f"<li>{escape(str(bullet).lstrip('- ').strip())}</li>" for bullet in bullets)
    else:
        bullet_html = "<li>No supporting insight bullets available.</li>"

    inspect_href = inspect_report_filename(brand_id)

    return f"""
    <section class="brand-section" id="{escape(brand_id)}">
      <div class="brand-topline">
        <div>
          <p class="section-kicker">Brand review</p>
          <h2>{escape(brand_name)}</h2>
          <p class="section-meta">{escape(_format_period(summary))} • {escape(str(summary.get("num_ads_sampled", 0)))} ads sampled • {escape(str(summary.get("num_active_ads", "n/a")))} currently active</p>
        </div>
        <a class="inspect-link" href="{escape(inspect_href)}">Inspect Raw Signals</a>
      </div>

      <div class="brand-lead-grid">
        <section class="hero-panel">
          <p class="panel-kicker">Operator Angle</p>
          <p class="hero-angle">{escape(personalization_line or "No outreach line available.")}</p>
          <ul class="insight-list">{bullet_html}</ul>
        </section>

        <aside class="support-panel">
          <p class="panel-kicker">Coverage + Context</p>
          <dl class="metric-list">{_render_metric_rows(summary, csv_row)}</dl>
        </aside>
      </div>

      <section class="evidence-section">
        <div class="section-heading-row">
          <div>
            <p class="section-kicker">Representative Creative Signals</p>
            <p class="section-note">Sanitized fixture samples that explain why the outreach angle is plausible.</p>
          </div>
        </div>
        <div class="evidence-grid">{_render_evidence_cards(tagged_ads)}</div>
      </section>

      <div class="support-grid">
        <section class="support-card">
          <p class="panel-kicker">Top Hooks</p>
          <ul class="ranked-list">{_render_ranked_items(summary.get("dominant_hook_types", []), "hook_type")}</ul>
        </section>
        <section class="support-card">
          <p class="panel-kicker">Top Value Props</p>
          <ul class="ranked-list">{_render_ranked_items(summary.get("dominant_value_props", []), "value_prop")}</ul>
        </section>
      </div>
    </section>
    """


def _shell(title: str, body: str) -> str:
    return f"""<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{escape(title)}</title>
    <style>
      :root {{
        color-scheme: light;
        --bg: #f2f5f1;
        --surface: #fbfcf8;
        --surface-strong: #f6f9f3;
        --ink: #101714;
        --muted: #53615a;
        --line: #d5ddd5;
        --accent: #0f6c63;
        --accent-soft: rgba(15, 108, 99, 0.12);
        --warning: #9f6128;
      }}

      * {{
        box-sizing: border-box;
      }}

      body {{
        margin: 0;
        font-family: "Avenir Next", "Segoe UI", "Helvetica Neue", sans-serif;
        color: var(--ink);
        background:
          linear-gradient(rgba(16, 23, 20, 0.035) 1px, transparent 1px),
          linear-gradient(90deg, rgba(16, 23, 20, 0.035) 1px, transparent 1px),
          linear-gradient(180deg, #edf2ed 0%, var(--bg) 100%);
        background-size: 24px 24px, 24px 24px, auto;
      }}

      a {{
        color: var(--accent);
        text-decoration: none;
      }}

      a:hover {{
        text-decoration: underline;
      }}

      main {{
        max-width: 1180px;
        margin: 0 auto;
        padding: clamp(28px, 4vw, 52px) 18px 80px;
      }}

      h1, h2, h3, h4, p {{
        margin: 0;
      }}

      .eyebrow,
      .section-kicker,
      .panel-kicker,
      .badge {{
        text-transform: uppercase;
        letter-spacing: 0.12em;
        font-size: 0.76rem;
      }}

      .page-header {{
        display: grid;
        grid-template-columns: minmax(0, 1.8fr) minmax(280px, 1fr);
        gap: 18px;
        align-items: end;
        margin-bottom: 24px;
      }}

      .eyebrow {{
        color: var(--accent);
        margin-bottom: 14px;
      }}

      h1 {{
        max-width: 12ch;
        font-size: clamp(2.5rem, 5vw, 4.8rem);
        line-height: 0.92;
        letter-spacing: -0.04em;
      }}

      .intro {{
        max-width: 64ch;
        margin-top: 18px;
        color: var(--muted);
        font-size: 1.05rem;
        line-height: 1.65;
      }}

      .run-rail {{
        display: grid;
        gap: 12px;
      }}

      .run-card,
      .snapshot-card,
      .brand-section,
      .support-card,
      .support-panel,
      .hero-panel,
      .evidence-card,
      .inspect-card,
      .table-wrap,
      pre {{
        background: color-mix(in srgb, var(--surface) 92%, white);
        border: 1px solid var(--line);
        box-shadow: 0 10px 32px rgba(24, 37, 29, 0.06);
      }}

      .run-card {{
        padding: 18px;
        border-radius: 16px;
      }}

      .run-card strong {{
        display: block;
        margin-top: 8px;
        font-size: 1.35rem;
      }}

      .run-card p {{
        color: var(--muted);
        line-height: 1.5;
      }}

      .section-heading-row {{
        display: flex;
        align-items: end;
        justify-content: space-between;
        gap: 12px;
        margin-bottom: 14px;
      }}

      .section-kicker,
      .panel-kicker {{
        color: var(--accent);
        margin-bottom: 12px;
      }}

      .section-note,
      .section-meta,
      .muted {{
        color: var(--muted);
        line-height: 1.55;
      }}

      .snapshot-card {{
        border-radius: 20px;
        padding: 20px;
        margin-bottom: 28px;
      }}

      table {{
        width: 100%;
        border-collapse: collapse;
      }}

      th,
      td {{
        text-align: left;
        padding: 14px 12px;
        vertical-align: top;
        border-top: 1px solid var(--line);
      }}

      th {{
        color: var(--muted);
        font-size: 0.88rem;
        font-weight: 600;
        border-top: 0;
      }}

      td {{
        font-size: 0.98rem;
        line-height: 1.5;
      }}

      .brand-section {{
        border-radius: 22px;
        padding: 22px;
        margin-top: 20px;
      }}

      .brand-topline {{
        display: flex;
        align-items: start;
        justify-content: space-between;
        gap: 16px;
        margin-bottom: 18px;
      }}

      .brand-topline h2 {{
        font-size: clamp(1.8rem, 3vw, 2.5rem);
        line-height: 1;
        letter-spacing: -0.03em;
      }}

      .inspect-link,
      .back-link {{
        display: inline-flex;
        align-items: center;
        gap: 8px;
        border: 1px solid var(--line);
        background: var(--surface-strong);
        border-radius: 999px;
        padding: 10px 14px;
        font-weight: 600;
        white-space: nowrap;
      }}

      .brand-lead-grid {{
        display: grid;
        grid-template-columns: minmax(0, 1.7fr) minmax(260px, 1fr);
        gap: 16px;
      }}

      .hero-panel,
      .support-panel,
      .support-card,
      .inspect-card,
      .table-wrap {{
        border-radius: 18px;
        padding: 18px;
      }}

      .hero-panel {{
        position: relative;
        overflow: hidden;
      }}

      .hero-panel::before {{
        content: "";
        position: absolute;
        inset: 0 auto auto 0;
        width: 180px;
        height: 180px;
        background: radial-gradient(circle, rgba(15, 108, 99, 0.14) 0%, transparent 70%);
        pointer-events: none;
      }}

      .hero-angle {{
        position: relative;
        z-index: 1;
        max-width: 34ch;
        font-family: "Iowan Old Style", "Palatino Linotype", Georgia, serif;
        font-size: clamp(1.35rem, 2vw, 1.8rem);
        line-height: 1.45;
      }}

      .metric-list {{
        margin: 0;
      }}

      .metric-list div {{
        display: flex;
        justify-content: space-between;
        gap: 16px;
        padding: 12px 0;
        border-top: 1px solid var(--line);
      }}

      .metric-list div:first-child {{
        border-top: 0;
        padding-top: 0;
      }}

      .metric-list dt {{
        color: var(--muted);
      }}

      .metric-list dd {{
        margin: 0;
        font-weight: 700;
        text-align: right;
      }}

      .insight-list,
      .ranked-list {{
        margin: 18px 0 0;
        padding-left: 20px;
        color: var(--muted);
      }}

      .insight-list li,
      .ranked-list li {{
        margin-bottom: 10px;
      }}

      .support-grid,
      .evidence-grid,
      .inspect-grid {{
        display: grid;
        gap: 16px;
      }}

      .evidence-section {{
        margin-top: 18px;
      }}

      .evidence-grid {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }}

      .evidence-card {{
        border-radius: 18px;
        padding: 18px;
      }}

      .evidence-card-top {{
        display: grid;
        gap: 12px;
      }}

      .chip-list {{
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        list-style: none;
        padding: 0;
        margin: 0;
      }}

      .chip-list li,
      .badge {{
        display: inline-flex;
        align-items: center;
        border-radius: 999px;
        background: var(--accent-soft);
        color: var(--accent);
        padding: 6px 10px;
      }}

      .sample-meta {{
        color: var(--muted);
        font-size: 0.92rem;
      }}

      .evidence-card h4,
      .inspect-card h3 {{
        margin-top: 14px;
        font-size: 1.12rem;
        line-height: 1.35;
      }}

      .sample-copy {{
        margin-top: 10px;
        line-height: 1.6;
      }}

      .sample-why {{
        margin-top: 14px;
        padding-top: 14px;
        border-top: 1px solid var(--line);
        color: var(--muted);
        line-height: 1.55;
      }}

      .sample-why span {{
        display: block;
        margin-bottom: 6px;
        color: var(--ink);
        font-weight: 700;
      }}

      .support-grid {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
        margin-top: 18px;
      }}

      .ranked-list {{
        list-style: none;
        padding-left: 0;
      }}

      .ranked-list li {{
        display: flex;
        justify-content: space-between;
        gap: 12px;
        padding: 10px 0;
        border-top: 1px solid var(--line);
      }}

      .ranked-list li:first-child {{
        border-top: 0;
        padding-top: 0;
      }}

      .empty-state {{
        color: var(--muted);
      }}

      .inspect-layout {{
        display: grid;
        gap: 18px;
      }}

      .inspect-grid {{
        grid-template-columns: minmax(0, 1.1fr) minmax(0, 0.9fr);
      }}

      .table-wrap,
      pre {{
        overflow-x: auto;
      }}

      pre {{
        border-radius: 18px;
        padding: 18px;
        white-space: pre-wrap;
        line-height: 1.5;
        font-size: 0.9rem;
      }}

      .wip-note {{
        margin-top: 12px;
        color: var(--muted);
        max-width: 68ch;
        line-height: 1.6;
      }}

      @media (max-width: 960px) {{
        .page-header,
        .brand-lead-grid,
        .inspect-grid {{
          grid-template-columns: 1fr;
        }}
      }}

      @media (max-width: 760px) {{
        .brand-topline {{
          flex-direction: column;
          align-items: flex-start;
        }}

        .evidence-grid,
        .support-grid {{
          grid-template-columns: 1fr;
        }}

        th:nth-child(2),
        td:nth-child(2) {{
          display: none;
        }}
      }}
    </style>
  </head>
  <body>
    {body}
  </body>
</html>
"""


def render_demo_report(
    summaries: dict,
    insights: dict,
    csv_rows: list[dict],
    tagged_ads_by_brand: dict[str, list[dict]] | None = None,
) -> str:
    """Render an operator-facing HTML report for the fixture-backed demo."""
    tagged_ads_by_brand = tagged_ads_by_brand or {}
    csv_rows_by_brand = {row.get("Brand", ""): row for row in csv_rows}
    brand_sections = []

    for brand_id, summary in summaries.items():
        brand_name = summary.get("brand_name", brand_id.replace("_", " ").title())
        brand_sections.append(
            _render_brand_section(
                brand_id=brand_id,
                summary=summary,
                insight=insights.get(brand_id, {}),
                csv_row=csv_rows_by_brand.get(brand_name, {}),
                tagged_ads=tagged_ads_by_brand.get(brand_id, []),
            )
        )

    page = f"""
    <main>
      <header class="page-header">
        <div>
          <p class="eyebrow">Fixture-backed operator demo</p>
          <h1>Creative signals you can cite in outbound.</h1>
          <p class="intro">
            This public demo keeps the pipeline inspectable: each brand angle is backed by representative tagged samples,
            supporting summary metrics, and a WIP drill-down into the raw signal layer.
          </p>
        </div>

        <div class="run-rail">
          <section class="run-card">
            <p class="section-kicker">Run scope</p>
            <strong>{escape(str(len(summaries)))}</strong>
            <p>Brands in the current fixture-backed pass.</p>
          </section>
          <section class="run-card">
            <p class="section-kicker">Mode</p>
            <strong>Deterministic</strong>
            <p>No live APIs or hidden state required to inspect the output.</p>
          </section>
          <section class="run-card">
            <p class="section-kicker">Proof path</p>
            <strong>Report + drill-down</strong>
            <p>Use the inspect links to view the raw tagged signals behind each outreach angle.</p>
          </section>
        </div>
      </header>

      <section class="snapshot-card">
        <div class="section-heading-row">
          <div>
            <p class="section-kicker">Cross-Brand Snapshot</p>
            <p class="section-note">Quick compare for operators who want the angle, the sample depth, and the leading creative pattern at a glance.</p>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Brand</th>
                <th>Operator angle</th>
                <th>Ads sampled</th>
                <th>Creator-led share</th>
                <th>Leading hook</th>
                <th>Inspect</th>
              </tr>
            </thead>
            <tbody>
              {_render_snapshot_rows(summaries, insights, csv_rows_by_brand)}
            </tbody>
          </table>
        </div>
      </section>

      {"".join(brand_sections)}
    </main>
    """
    return _shell("Lumiad Ad Intel Demo", page)


def render_brand_inspect_report(
    brand_id: str,
    summary: dict,
    insight: dict,
    csv_row: dict,
    tagged_ads: list[dict],
) -> str:
    """Render a lightweight WIP inspect page for a brand."""
    brand_name = summary.get("brand_name", brand_id.replace("_", " ").title())
    payload_preview = {
        "summary": summary,
        "insight": insight,
        "csv_row": csv_row,
        "tagged_ads": tagged_ads,
    }

    rows = []
    for tagged_ad in tagged_ads:
        rows.append(
            f"""
            <tr>
              <td>{escape(str(tagged_ad.get("ad_id", "n/a")))}</td>
              <td>{escape(_fmt_label(tagged_ad.get("creative_format")))}</td>
              <td>{escape("Yes" if tagged_ad.get("is_ugc_style") else "No")}</td>
              <td>{escape(_fmt_label(tagged_ad.get("hook_type")))}</td>
              <td>{escape(_fmt_label(tagged_ad.get("primary_value_prop")))}</td>
              <td>{escape(_fmt_label(tagged_ad.get("emotional_tone")))}</td>
              <td>{escape(str(tagged_ad.get("headline") or tagged_ad.get("product_category") or "n/a"))}</td>
            </tr>
            """
        )

    rows_html = "".join(rows) or '<tr><td colspan="7">No tagged ads available.</td></tr>'

    page = f"""
    <main>
      <header class="page-header">
        <div>
          <a class="back-link" href="report.html">Back to report</a>
          <p class="eyebrow" style="margin-top: 16px;">Inspect Raw Signals</p>
          <h1>{escape(brand_name)}</h1>
          <p class="intro">
            WIP drill-down for operators who want to sanity-check the summary against the raw tagged signal layer.
            The next iteration can add creative thumbnails, raw copy, and confidence traces.
          </p>
        </div>

        <div class="run-rail">
          <section class="run-card">
            <p class="section-kicker">Operator angle</p>
            <strong>{escape(csv_row.get("personalization_line") or insight.get("personalization_line") or "n/a")}</strong>
          </section>
          <section class="run-card">
            <p class="section-kicker">WIP drill-down</p>
            <strong>Raw metrics + tagged samples</strong>
            <p>This page is intentionally transparent about what the current public demo can already expose.</p>
          </section>
        </div>
      </header>

      <div class="inspect-layout">
        <div class="inspect-grid">
          <section class="inspect-card">
            <p class="panel-kicker">Summary metrics</p>
            <dl class="metric-list">{_render_metric_rows(summary, csv_row)}</dl>
          </section>

          <section class="inspect-card">
            <p class="panel-kicker">Dominant signals</p>
            <div class="support-grid" style="grid-template-columns: 1fr;">
              <div>
                <h3>Top Hooks</h3>
                <ul class="ranked-list">{_render_ranked_items(summary.get("dominant_hook_types", []), "hook_type")}</ul>
              </div>
              <div>
                <h3>Top Value Props</h3>
                <ul class="ranked-list">{_render_ranked_items(summary.get("dominant_value_props", []), "value_prop")}</ul>
              </div>
            </div>
          </section>
        </div>

        <section class="inspect-card">
          <p class="panel-kicker">Tagged ad sample</p>
          <p class="wip-note">
            These sanitized rows show the signal layer currently feeding the summary. The visual and copy-level drill-down is the next obvious extension.
          </p>
          <div class="table-wrap" style="margin-top: 16px;">
            <table>
              <thead>
                <tr>
                  <th>Ad ID</th>
                  <th>Format</th>
                  <th>Creator-led</th>
                  <th>Hook</th>
                  <th>Value prop</th>
                  <th>Tone</th>
                  <th>Representative sample</th>
                </tr>
              </thead>
              <tbody>
                {rows_html}
              </tbody>
            </table>
          </div>
        </section>

        <section>
          <p class="section-kicker">Raw payload preview</p>
          <pre>{escape(json.dumps(payload_preview, indent=2))}</pre>
        </section>
      </div>
    </main>
    """
    return _shell(f"{brand_name} Inspect View", page)
