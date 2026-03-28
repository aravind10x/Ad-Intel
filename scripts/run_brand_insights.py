#!/usr/bin/env python3
"""
Phase 6 Integration Script: Generate brand insights and personalization.

This script generates insights for one or more brands and displays the
insight_bullets and personalization_line for manual inspection.

Usage:
    python scripts/run_brand_insights.py bowflex
    python scripts/run_brand_insights.py bowflex another_brand
    python scripts/run_brand_insights.py --all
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
from lumiad_adintel.brand_insights import (
    generate_insights_for_brand,
    select_representative_ads,
    save_brand_insights,
)


def count_words(text: str) -> int:
    """Count words in text."""
    if not text:
        return 0
    return len(text.split())


def print_insights(brand_id: str, insights: dict, summary: BrandSummary):
    """Print insights in a human-readable format for manual inspection."""
    print(f"\n{'='*70}")
    print(f"BRAND INSIGHTS: {summary.brand_name} ({brand_id})")
    print(f"{'='*70}")
    
    print(f"\n📊 Summary Context:")
    print(f"   • Ads analyzed: {summary.num_ads_sampled}")
    print(f"   • Video: {summary.pct_video*100:.0f}% | Static: {summary.pct_static*100:.0f}%")
    print(f"   • UGC-style: {summary.pct_ugc_style*100:.0f}% | With people: {summary.pct_with_human_on_screen*100:.0f}%")
    
    if summary.dominant_hook_types:
        top_hook = summary.dominant_hook_types[0]
        print(f"   • Top hook: {top_hook['hook_type']} ({top_hook['share']*100:.0f}%)")
    
    if summary.dominant_value_props:
        top_prop = summary.dominant_value_props[0]
        print(f"   • Top value prop: {top_prop['value_prop']} ({top_prop['share']*100:.0f}%)")
    
    print(f"\n💡 INSIGHT BULLETS:")
    for i, bullet in enumerate(insights["insight_bullets"], 1):
        word_count = count_words(bullet)
        print(f"\n   {i}. {bullet}")
        print(f"      [{word_count} words]")
    
    print(f"\n✉️  PERSONALIZATION LINE:")
    personalization = insights["personalization_line"]
    word_count = count_words(personalization)
    print(f"\n   \"{personalization}\"")
    print(f"   [{word_count} words]")
    
    print(f"\n{'='*70}")


def main():
    parser = argparse.ArgumentParser(
        description="Generate brand insights and personalization (Phase 6)"
    )
    parser.add_argument(
        "brand_ids",
        nargs="*",
        help="Brand ID(s) to process",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Process all brands in summaries file",
    )
    parser.add_argument(
        "--tagged-dir",
        type=Path,
        default=Path("data/tagged"),
        help="Directory containing tagged ad JSON files",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("data/raw"),
        help="Directory containing raw ad JSON files",
    )
    parser.add_argument(
        "--summaries",
        type=Path,
        default=Path("data/intermediate/summaries.json"),
        help="Path to summaries.json from Phase 5",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/intermediate/brand_insights.json"),
        help="Output path for insights JSON",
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
    
    # Determine brands to process
    if args.all:
        with open(args.summaries) as f:
            summaries_data = json.load(f)
        brand_ids = list(summaries_data.keys())
    elif args.brand_ids:
        brand_ids = args.brand_ids
    else:
        parser.error("Provide brand ID(s) or use --all")
    
    # Check prerequisites
    if not args.summaries.exists():
        logger.error(f"Summaries file not found: {args.summaries}")
        logger.error("Run Phase 5 (summarize_brands) first")
        sys.exit(1)
    
    print(f"\n{'='*70}")
    print(f"PHASE 6: Brand Insights & Personalization")
    print(f"{'='*70}")
    print(f"Brands to process: {', '.join(brand_ids)}")
    print(f"Summaries file: {args.summaries}")
    print(f"Output: {args.out}")
    
    # Load summaries
    with open(args.summaries) as f:
        summaries_data = json.load(f)
    
    all_insights = {}
    
    for brand_id in brand_ids:
        if brand_id not in summaries_data:
            logger.error(f"Brand {brand_id} not found in summaries")
            continue
        
        summary = BrandSummary(**summaries_data[brand_id])
        
        logger.info(f"Generating insights for {brand_id}...")
        
        insights = generate_insights_for_brand(
            brand_id=brand_id,
            tagged_dir=args.tagged_dir,
            raw_dir=args.raw_dir,
            summaries_file=args.summaries,
        )
        
        if insights:
            all_insights[brand_id] = insights
            print_insights(brand_id, insights, summary)
        else:
            logger.error(f"Failed to generate insights for {brand_id}")
    
    # Save all insights
    if all_insights:
        save_brand_insights(all_insights, args.out)
        
        print(f"\n{'='*70}")
        print(f"RESULTS")
        print(f"{'='*70}")
        print(f"✅ Generated insights for {len(all_insights)} brand(s)")
        print(f"📁 Output saved to: {args.out}")
    else:
        print(f"\n❌ No insights were generated")
        sys.exit(1)


if __name__ == "__main__":
    main()

