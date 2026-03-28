#!/usr/bin/env python
"""
Phase 8 - Full End-to-End Pipeline Runner.

This script runs the complete ad intelligence pipeline for one or more brands:
1. Fetch ads (SearchAPI) - if raw data doesn't exist
2. Tag ads (LLM) - if tagged data doesn't exist
3. Summarize brands (aggregation)
4. Generate insights & personalization (LLM)
5. Generate outreach CSV

It also outputs a Go/No-Go checklist for human review.

Usage:
    # Run for specific brands
    python scripts/run_full_pipeline_for_brands.py --brand bowflex
    
    # Run for all brands in input CSV
    python scripts/run_full_pipeline_for_brands.py --input_csv Lumiad_Hardlines_Outbound_sample.csv
    
    # Skip fetching/tagging (use cached data)
    python scripts/run_full_pipeline_for_brands.py --brand bowflex --skip-fetch --skip-tag
    
    # Show Go/No-Go checklist
    python scripts/run_full_pipeline_for_brands.py --brand bowflex --checklist
"""
import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

# Add src to path for direct script execution
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from dotenv import load_dotenv
from loguru import logger

# Load environment variables from .env file
load_dotenv()


# Pipeline stage functions
def run_fetch_stage(brand_id: str, page_id: str, raw_dir: Path) -> bool:
    """Fetch ads for a brand from SearchAPI."""
    from lumiad_adintel.searchapi_client import fetch_meta_ads, normalize_ads
    from datetime import date, timedelta
    
    output_file = raw_dir / f"{brand_id}_raw.json"
    
    if output_file.exists():
        logger.info(f"  ✓ Raw data already exists: {output_file}")
        return True
    
    try:
        logger.info(f"  Fetching ads for {brand_id} (page_id={page_id})...")
        
        end_date = date.today()
        start_date = end_date - timedelta(days=90)
        
        response = fetch_meta_ads(
            page_id=page_id,
            country="US",
            start_date=start_date,
            end_date=end_date,
        )
        
        # Save raw response
        raw_dir.mkdir(parents=True, exist_ok=True)
        with open(output_file, "w") as f:
            json.dump(response, f, indent=2)
        
        ad_count = len(response.get("ads", []))
        logger.info(f"  ✓ Fetched {ad_count} ads → {output_file}")
        return True
        
    except Exception as e:
        logger.error(f"  ✗ Failed to fetch ads: {e}")
        return False


def run_tag_stage(brand_id: str, raw_dir: Path, tagged_dir: Path) -> bool:
    """Tag ads for a brand using LLM."""
    from lumiad_adintel.tag_ads import (
        load_raw_ads_for_brand,
        tag_ads_batch,
        save_tagged_ads,
    )
    
    output_file = tagged_dir / f"{brand_id}.json"
    
    if output_file.exists():
        logger.info(f"  ✓ Tagged data already exists: {output_file}")
        return True
    
    try:
        logger.info(f"  Loading raw ads for {brand_id}...")
        raw_ads = load_raw_ads_for_brand(raw_dir, brand_id)
        
        if not raw_ads:
            logger.warning(f"  ⚠ No raw ads found for {brand_id}")
            return False
        
        logger.info(f"  Tagging {len(raw_ads)} ads...")
        tagged_ads = tag_ads_batch(raw_ads, continue_on_error=True)
        
        if not tagged_ads:
            logger.warning(f"  ⚠ No ads were successfully tagged")
            return False
        
        save_tagged_ads(tagged_ads, output_file)
        logger.info(f"  ✓ Tagged {len(tagged_ads)} ads → {output_file}")
        return True
        
    except Exception as e:
        logger.error(f"  ✗ Failed to tag ads: {e}")
        return False


def run_summarize_stage(brand_id: str, brand_name: str, tagged_dir: Path, summaries_file: Path) -> bool:
    """Generate brand summary from tagged ads."""
    from datetime import date, timedelta
    from lumiad_adintel.summarize_brands import (
        load_tagged_ads_for_brand,
        aggregate_brand_summary,
        save_brand_summaries,
    )
    
    try:
        logger.info(f"  Loading tagged ads for {brand_id}...")
        ad_tags = load_tagged_ads_for_brand(tagged_dir, brand_id)
        
        if not ad_tags:
            logger.warning(f"  ⚠ No tagged ads found for {brand_id}")
            return False
        
        # Calculate period (last 90 days)
        period_end = date.today().isoformat()
        period_start = (date.today() - timedelta(days=90)).isoformat()
        
        logger.info(f"  Aggregating summary from {len(ad_tags)} ads...")
        summary = aggregate_brand_summary(brand_id, brand_name, ad_tags, period_start, period_end)
        
        # Load existing summaries and update
        if summaries_file.exists():
            with open(summaries_file) as f:
                summaries = json.load(f)
        else:
            summaries = {}
        
        # Add new summary as dict (summaries from file are already dicts)
        summaries[brand_id] = summary.model_dump()
        
        # Save directly as JSON (not using save_brand_summaries which expects BrandSummary objects)
        summaries_file.parent.mkdir(parents=True, exist_ok=True)
        with open(summaries_file, "w") as f:
            json.dump(summaries, f, indent=2)
        
        logger.info(f"  ✓ Summary generated → {summaries_file}")
        return True
        
    except Exception as e:
        logger.error(f"  ✗ Failed to generate summary: {e}")
        return False


def run_insights_stage(brand_id: str, tagged_dir: Path, raw_dir: Path, 
                       summaries_file: Path, insights_file: Path) -> bool:
    """Generate brand insights and personalization."""
    from lumiad_adintel.brand_insights import generate_insights_for_brand, save_brand_insights
    
    try:
        logger.info(f"  Generating insights for {brand_id}...")
        
        result = generate_insights_for_brand(
            brand_id=brand_id,
            tagged_dir=tagged_dir,
            raw_dir=raw_dir,
            summaries_file=summaries_file,
        )
        
        if not result:
            logger.warning(f"  ⚠ Failed to generate insights for {brand_id}")
            return False
        
        # Load existing insights and update
        if insights_file.exists():
            with open(insights_file) as f:
                insights = json.load(f)
        else:
            insights = {}
        
        insights[brand_id] = result
        save_brand_insights(insights, insights_file)
        
        logger.info(f"  ✓ Insights generated ({len(result['insight_bullets'])} bullets) → {insights_file}")
        return True
        
    except Exception as e:
        logger.error(f"  ✗ Failed to generate insights: {e}")
        return False


def run_csv_stage(input_csv: Path, insights_file: Path, summaries_file: Path, output_csv: Path) -> dict:
    """Generate final outreach CSV."""
    from lumiad_adintel.generate_outreach_csv import generate_outreach_csv
    
    try:
        logger.info(f"  Generating outreach CSV...")
        
        result = generate_outreach_csv(
            input_csv=input_csv,
            insights_json=insights_file,
            summaries_json=summaries_file if summaries_file.exists() else None,
            output_csv=output_csv,
        )
        
        logger.info(f"  ✓ CSV generated with {result['num_rows']} rows → {output_csv}")
        return result
        
    except Exception as e:
        logger.error(f"  ✗ Failed to generate CSV: {e}")
        return None


def print_brand_summary(brand_id: str, summaries_file: Path, insights_file: Path):
    """Print a human-readable summary for a brand."""
    from lumiad_adintel.models import BrandSummary
    
    print(f"\n{'='*70}")
    print(f"BRAND SUMMARY: {brand_id.upper()}")
    print(f"{'='*70}")
    
    # Load and display summary
    if summaries_file.exists():
        with open(summaries_file) as f:
            summaries = json.load(f)
        
        if brand_id in summaries:
            summary = BrandSummary(**summaries[brand_id])
            print(f"\n📊 AGGREGATED METRICS:")
            print(f"   Brand Name:      {summary.brand_name}")
            print(f"   Period:          {summary.period_start} → {summary.period_end}")
            print(f"   Ads Sampled:     {summary.num_ads_sampled}")
            print(f"   Active Ads:      {summary.num_active_ads}")
            print(f"\n   Creative Mix:")
            print(f"   • Video:         {summary.pct_video*100:.0f}%")
            print(f"   • Static:        {summary.pct_static*100:.0f}%")
            print(f"   • UGC Style:     {summary.pct_ugc_style*100:.0f}%")
            print(f"   • Human on Screen: {summary.pct_with_human_on_screen*100:.0f}%")
            
            print(f"\n   Top Hook Types:")
            for item in summary.dominant_hook_types[:3]:
                print(f"   • {item['hook_type']}: {item['share']*100:.0f}%")
            
            print(f"\n   Top Value Props:")
            for item in summary.dominant_value_props[:3]:
                print(f"   • {item['value_prop']}: {item['share']*100:.0f}%")
    
    # Load and display insights
    if insights_file.exists():
        with open(insights_file) as f:
            insights = json.load(f)
        
        if brand_id in insights:
            data = insights[brand_id]
            print(f"\n💡 INSIGHT BULLETS:")
            for bullet in data.get("insight_bullets", []):
                print(f"   {bullet}")
            
            print(f"\n✉️  PERSONALIZATION LINE:")
            print(f"   {data.get('personalization_line', 'N/A')}")
    
    print(f"\n{'='*70}\n")


def print_go_no_go_checklist(brand_ids: list, insights_file: Path, summaries_file: Path):
    """Print Go/No-Go checklist for human review."""
    print("\n" + "="*70)
    print("GO/NO-GO CHECKLIST FOR OUTREACH")
    print("="*70)
    
    # Load data
    insights = {}
    summaries = {}
    
    if insights_file.exists():
        with open(insights_file) as f:
            insights = json.load(f)
    
    if summaries_file.exists():
        with open(summaries_file) as f:
            summaries = json.load(f)
    
    print("\n📋 For each brand, verify:\n")
    
    for brand_id in brand_ids:
        print(f"\n--- {brand_id.upper()} ---")
        
        if brand_id not in insights:
            print("   ⚠️  No insights generated - SKIP")
            continue
        
        data = insights[brand_id]
        summary = summaries.get(brand_id, {})
        
        personalization = data.get("personalization_line", "")
        
        print(f"\n   Personalization Line:")
        print(f"   \"{personalization[:100]}{'...' if len(personalization) > 100 else ''}\"")
        
        print(f"\n   ☐ 1. Are factual claims accurate?")
        print(f"        (e.g., '{summary.get('pct_ugc_style', 0)*100:.0f}% UGC' - verify against Meta Ads Library)")
        
        print(f"\n   ☐ 2. Does it reference real patterns?")
        hooks = [h['hook_type'] for h in summary.get('dominant_hook_types', [])[:2]]
        print(f"        (hooks mentioned: {', '.join(hooks) if hooks else 'none'})")
        
        print(f"\n   ☐ 3. Is the tone professional (not creepy)?")
        creepy_check = "✓" if "analyzed" not in personalization.lower() else "⚠️ CHECK"
        print(f"        {creepy_check} No mention of 'analyzed', 'scraped', 'algorithm'")
        
        print(f"\n   ☐ 4. Would you send this to a CMO without editing?")
        print(f"        Rate: [ ] 80-90% confident  [ ] 50-60% needs tweaking")
    
    print("\n" + "-"*70)
    print("OVERALL DECISION:")
    print("   [ ] GO - Ready for Instantly batch (maybe quick skim edit)")
    print("   [ ] NO-GO - Needs prompt/aggregation tweaks")
    print("="*70 + "\n")


def load_brands_from_csv(input_csv: Path) -> list[dict]:
    """Load brand information from input CSV."""
    brands = []
    
    with open(input_csv, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            brand_name = row.get("Brand", "")
            page_id = row.get("Facebook Page ID", "")
            
            if brand_name and page_id:
                # Normalize brand name to brand_id
                brand_id = brand_name.lower().replace(" ", "_").replace("-", "_")
                brands.append({
                    "brand_id": brand_id,
                    "brand_name": brand_name,
                    "page_id": page_id,
                })
    
    return brands


def main():
    parser = argparse.ArgumentParser(
        description="Phase 8: Full End-to-End Pipeline Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Run full pipeline for Bowflex (uses cached data if available)
    python scripts/run_full_pipeline_for_brands.py --brand bowflex
    
    # Run for all brands in CSV
    python scripts/run_full_pipeline_for_brands.py --input_csv Lumiad_Hardlines_Outbound_sample.csv
    
    # Skip fetching and tagging, just regenerate summaries/insights/CSV
    python scripts/run_full_pipeline_for_brands.py --brand bowflex --skip-fetch --skip-tag
    
    # Show Go/No-Go checklist
    python scripts/run_full_pipeline_for_brands.py --brand bowflex --checklist
        """,
    )
    parser.add_argument(
        "--brand",
        type=str,
        action="append",
        dest="brands",
        help="Brand ID to process (can be repeated)",
    )
    parser.add_argument(
        "--input_csv", "--input-csv",
        type=Path,
        help="Input CSV with brand information (alternative to --brand)",
    )
    parser.add_argument(
        "--output_csv", "--output-csv",
        type=Path,
        default=Path("data/output/brands_with_personalization.csv"),
        help="Output CSV path",
    )
    parser.add_argument(
        "--skip-fetch",
        action="store_true",
        help="Skip fetching ads (use existing raw data)",
    )
    parser.add_argument(
        "--skip-tag",
        action="store_true",
        help="Skip tagging ads (use existing tagged data)",
    )
    parser.add_argument(
        "--checklist",
        action="store_true",
        help="Show Go/No-Go checklist at the end",
    )
    parser.add_argument(
        "--summary-only",
        action="store_true",
        help="Only print brand summaries, don't run pipeline",
    )
    
    args = parser.parse_args()
    
    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level="INFO", format="<level>{message}</level>")
    
    # Setup paths
    raw_dir = Path("data/raw")
    tagged_dir = Path("data/tagged")
    summaries_file = Path("data/intermediate/summaries.json")
    insights_file = Path("data/intermediate/brand_insights.json")
    
    # Determine brands to process
    brands_to_process = []
    
    if args.brands:
        for brand_id in args.brands:
            brands_to_process.append({
                "brand_id": brand_id.lower(),
                "brand_name": brand_id.title(),
                "page_id": None,  # Will need to get from CSV or skip fetch
            })
    
    if args.input_csv:
        if not args.input_csv.exists():
            logger.error(f"Input CSV not found: {args.input_csv}")
            sys.exit(1)
        brands_to_process.extend(load_brands_from_csv(args.input_csv))
    
    if not brands_to_process:
        logger.error("No brands specified. Use --brand or --input_csv")
        sys.exit(1)
    
    # Remove duplicates by brand_id
    seen = set()
    unique_brands = []
    for b in brands_to_process:
        if b["brand_id"] not in seen:
            seen.add(b["brand_id"])
            unique_brands.append(b)
    brands_to_process = unique_brands
    
    brand_ids = [b["brand_id"] for b in brands_to_process]
    
    # Summary-only mode
    if args.summary_only:
        for brand in brands_to_process:
            print_brand_summary(brand["brand_id"], summaries_file, insights_file)
        return
    
    print("\n" + "="*70)
    print("PHASE 8: FULL END-TO-END PIPELINE")
    print("="*70)
    print(f"Brands to process: {', '.join(brand_ids)}")
    print(f"Output CSV: {args.output_csv}")
    print("="*70 + "\n")
    
    # Track results
    results = {brand_id: {"stages": {}} for brand_id in brand_ids}
    
    # Run pipeline for each brand
    for brand in brands_to_process:
        brand_id = brand["brand_id"]
        brand_name = brand["brand_name"]
        page_id = brand.get("page_id")
        
        print(f"\n▶ Processing {brand_id}...")
        
        # Stage 1: Fetch
        if not args.skip_fetch and page_id:
            results[brand_id]["stages"]["fetch"] = run_fetch_stage(brand_id, page_id, raw_dir)
        else:
            raw_exists = (raw_dir / f"{brand_id}_raw.json").exists()
            results[brand_id]["stages"]["fetch"] = raw_exists
            if args.skip_fetch:
                logger.info(f"  ⏭ Skipped fetch (--skip-fetch)")
            elif not page_id:
                logger.info(f"  ⏭ Skipped fetch (no page_id)")
        
        # Stage 2: Tag
        if not args.skip_tag:
            results[brand_id]["stages"]["tag"] = run_tag_stage(brand_id, raw_dir, tagged_dir)
        else:
            tagged_exists = (tagged_dir / f"{brand_id}.json").exists()
            results[brand_id]["stages"]["tag"] = tagged_exists
            logger.info(f"  ⏭ Skipped tagging (--skip-tag)")
        
        # Stage 3: Summarize
        results[brand_id]["stages"]["summarize"] = run_summarize_stage(
            brand_id, brand_name, tagged_dir, summaries_file
        )
        
        # Stage 4: Insights
        results[brand_id]["stages"]["insights"] = run_insights_stage(
            brand_id, tagged_dir, raw_dir, summaries_file, insights_file
        )
    
    # Stage 5: Generate CSV (for all brands)
    if args.input_csv:
        csv_result = run_csv_stage(args.input_csv, insights_file, summaries_file, args.output_csv)
    else:
        logger.warning("No input CSV specified - skipping CSV generation")
        csv_result = None
    
    # Print summaries
    print("\n" + "="*70)
    print("PIPELINE RESULTS")
    print("="*70)
    
    for brand_id in brand_ids:
        stages = results[brand_id]["stages"]
        status = "✓" if all(stages.values()) else "⚠"
        print(f"\n{status} {brand_id}:")
        for stage, success in stages.items():
            icon = "✓" if success else "✗"
            print(f"   {icon} {stage}")
        
        # Print brand summary
        print_brand_summary(brand_id, summaries_file, insights_file)
    
    if csv_result:
        print(f"\n📄 OUTPUT CSV:")
        print(f"   Path: {csv_result['output_path']}")
        print(f"   Total rows: {csv_result['num_rows']}")
        print(f"   With personalization: {csv_result['num_with_personalization']}")
    
    # Show checklist if requested
    if args.checklist:
        print_go_no_go_checklist(brand_ids, insights_file, summaries_file)
    
    print("\n✅ Pipeline complete!")
    print(f"   Run with --checklist to see Go/No-Go checklist")
    print(f"   Run with --summary-only to just view summaries\n")


if __name__ == "__main__":
    main()

