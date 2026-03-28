#!/usr/bin/env python3
"""
Phase 5 Integration Script: Aggregate tagged ads into brand summaries.

This script runs the aggregation pipeline for one or more brands and 
prints a human-readable summary for quick inspection.

Usage:
    python scripts/run_summarize_brands.py bowflex
    python scripts/run_summarize_brands.py bowflex another_brand
    python scripts/run_summarize_brands.py --all
    python scripts/run_summarize_brands.py bowflex --out summaries.json
"""
import argparse
import json
import sys
from pathlib import Path

# Add src to path for imports
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from loguru import logger

from lumiad_adintel.models import BrandSummary
from lumiad_adintel.summarize_brands import (
    summarize_brands,
    load_tagged_ads_for_brand,
    aggregate_brand_summary,
    get_brand_name_from_tagged,
)


def print_brand_summary(summary: BrandSummary):
    """Print a human-readable brand summary."""
    print(f"\n{'='*60}")
    print(f"BRAND SUMMARY: {summary.brand_name} ({summary.brand_id})")
    print(f"{'='*60}")
    print(f"Period: {summary.period_start} to {summary.period_end}")
    print(f"Ads analyzed: {summary.num_ads_sampled}")
    print(f"Active ads: {summary.num_active_ads}")
    
    print(f"\n📊 Creative Mix:")
    print(f"  • Video: {summary.pct_video*100:.0f}%")
    print(f"  • Static (image/carousel): {summary.pct_static*100:.0f}%")
    print(f"  • UGC-style: {summary.pct_ugc_style*100:.0f}%")
    print(f"  • With human on screen: {summary.pct_with_human_on_screen*100:.0f}%")
    
    if summary.dominant_hook_types:
        print(f"\n🎯 Dominant Hook Types:")
        for item in summary.dominant_hook_types[:5]:
            bar = "█" * int(item["share"] * 20)
            print(f"  • {item['hook_type']}: {item['share']*100:.0f}% {bar}")
    
    if summary.dominant_value_props:
        print(f"\n💡 Dominant Value Props:")
        for item in summary.dominant_value_props[:5]:
            bar = "█" * int(item["share"] * 20)
            print(f"  • {item['value_prop']}: {item['share']*100:.0f}% {bar}")
    
    # Optional fields
    if summary.approx_catalog_coverage_pct is not None:
        print(f"\n📦 Catalog Coverage: {summary.approx_catalog_coverage_pct*100:.0f}%")
    
    if summary.creative_refresh_rate_per_month is not None:
        print(f"🔄 Creative Refresh: {summary.creative_refresh_rate_per_month:.1f} ads/month")
    
    if summary.num_ads_older_than_60d_still_active is not None:
        print(f"⏰ Stale ads (>60d active): {summary.num_ads_older_than_60d_still_active}")


def print_json_summary(summary: BrandSummary):
    """Print BrandSummary as formatted JSON."""
    print(f"\n{'='*60}")
    print(f"JSON OUTPUT: {summary.brand_id}")
    print(f"{'='*60}")
    print(json.dumps(summary.model_dump(), indent=2))


def main():
    parser = argparse.ArgumentParser(
        description="Aggregate tagged ads into brand summaries (Phase 5)"
    )
    parser.add_argument(
        "brand_ids",
        nargs="*",
        help="Brand ID(s) to process",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Process all brands in tagged directory",
    )
    parser.add_argument(
        "--tagged-dir",
        type=Path,
        default=Path("data/tagged"),
        help="Directory containing tagged ad JSON files",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/intermediate/summaries.json"),
        help="Output path for summaries JSON",
    )
    parser.add_argument(
        "--period-start",
        type=str,
        help="Analysis period start (ISO date)",
    )
    parser.add_argument(
        "--period-end",
        type=str,
        help="Analysis period end (ISO date)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output JSON instead of human-readable summary",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging",
    )
    
    args = parser.parse_args()
    
    # Configure logging
    logger.remove()
    level = "DEBUG" if args.verbose else "INFO"
    logger.add(sys.stderr, level=level)
    
    # Determine which brands to process
    if args.all:
        brand_ids = None  # Will discover from directory
    elif args.brand_ids:
        brand_ids = args.brand_ids
    else:
        parser.error("Provide brand ID(s) or use --all to process all brands")
    
    print(f"\n{'='*60}")
    print(f"PHASE 5: Brand Aggregation")
    print(f"{'='*60}")
    print(f"Tagged directory: {args.tagged_dir}")
    print(f"Output: {args.out}")
    
    # Run summarization
    from datetime import date, timedelta
    
    period_end = args.period_end or date.today().isoformat()
    period_start = args.period_start or (date.today() - timedelta(days=90)).isoformat()
    
    # Get list of brands to process
    if brand_ids:
        print(f"Brands: {', '.join(brand_ids)}")
    else:
        tagged_files = list(args.tagged_dir.glob("*.json"))
        brand_ids = [f.stem for f in tagged_files]
        print(f"Brands (auto-detected): {', '.join(brand_ids)}")
    
    if not brand_ids:
        logger.error("No brands found to process")
        sys.exit(1)
    
    # Process each brand
    summaries = {}
    for brand_id in brand_ids:
        try:
            ad_tags = load_tagged_ads_for_brand(args.tagged_dir, brand_id)
            brand_name = get_brand_name_from_tagged(ad_tags)
            
            summary = aggregate_brand_summary(
                brand_id=brand_id,
                brand_name=brand_name,
                ad_tags=ad_tags,
                period_start=period_start,
                period_end=period_end,
            )
            
            summaries[brand_id] = summary
            
            # Print summary
            if args.json:
                print_json_summary(summary)
            else:
                print_brand_summary(summary)
                
        except FileNotFoundError as e:
            logger.error(str(e))
            continue
        except Exception as e:
            logger.error(f"Failed to summarize {brand_id}: {e}")
            continue
    
    # Save all summaries
    if summaries:
        from lumiad_adintel.summarize_brands import save_brand_summaries
        save_brand_summaries(summaries, args.out)
        
        print(f"\n{'='*60}")
        print(f"RESULTS")
        print(f"{'='*60}")
        print(f"✅ Summarized {len(summaries)} brand(s)")
        print(f"📁 Output saved to: {args.out}")
    else:
        print(f"\n❌ No brands were successfully summarized")
        sys.exit(1)


if __name__ == "__main__":
    main()

