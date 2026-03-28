#!/usr/bin/env python3
"""
Phase 4 Integration Script: Tag all ads for a single brand.

This script runs the tagging pipeline for one brand and prints a summary.
It's useful for testing and validation of the tagging pipeline.

Usage:
    python scripts/run_tag_brand.py bowflex
    python scripts/run_tag_brand.py --brand-id bowflex --raw-dir data/raw --out data/tagged
    python scripts/run_tag_brand.py bowflex --limit 5  # Tag only first 5 ads
    python scripts/run_tag_brand.py bowflex --dry-run  # Show what would be done
"""
import argparse
import json
import sys
from pathlib import Path

# Add src to path for imports
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from loguru import logger

from lumiad_adintel.llm_client import tag_ads_batch
from lumiad_adintel.tag_ads import load_raw_ads_for_brand, save_tagged_ads
from lumiad_adintel.models import AdTag


def print_summary(tagged_ads: list[AdTag], brand_id: str):
    """Print a summary of tagged ads."""
    if not tagged_ads:
        print(f"\n{'='*60}")
        print(f"SUMMARY: {brand_id}")
        print(f"{'='*60}")
        print("No ads were successfully tagged.")
        return
    
    print(f"\n{'='*60}")
    print(f"SUMMARY: {brand_id}")
    print(f"{'='*60}")
    print(f"Total ads tagged: {len(tagged_ads)}")
    
    # Format distribution
    formats = {}
    for ad in tagged_ads:
        formats[ad.creative_format] = formats.get(ad.creative_format, 0) + 1
    print(f"\nCreative formats:")
    for fmt, count in sorted(formats.items(), key=lambda x: -x[1]):
        pct = count / len(tagged_ads) * 100
        print(f"  - {fmt}: {count} ({pct:.0f}%)")
    
    # Hook type distribution
    hooks = {}
    for ad in tagged_ads:
        hooks[ad.hook_type] = hooks.get(ad.hook_type, 0) + 1
    print(f"\nHook types:")
    for hook, count in sorted(hooks.items(), key=lambda x: -x[1])[:5]:
        pct = count / len(tagged_ads) * 100
        print(f"  - {hook}: {count} ({pct:.0f}%)")
    
    # Message styles
    styles = {}
    for ad in tagged_ads:
        styles[ad.message_style] = styles.get(ad.message_style, 0) + 1
    print(f"\nMessage styles:")
    for style, count in sorted(styles.items(), key=lambda x: -x[1])[:5]:
        pct = count / len(tagged_ads) * 100
        print(f"  - {style}: {count} ({pct:.0f}%)")
    
    # UGC percentage
    ugc_count = sum(1 for ad in tagged_ads if ad.is_ugc_style)
    ugc_pct = ugc_count / len(tagged_ads) * 100
    print(f"\nUGC-style ads: {ugc_count} ({ugc_pct:.0f}%)")
    
    # Discount mentions
    discount_count = sum(1 for ad in tagged_ads if ad.mentions_discount)
    discount_pct = discount_count / len(tagged_ads) * 100
    print(f"Mentions discount: {discount_count} ({discount_pct:.0f}%)")
    
    # Value props
    value_props = {}
    for ad in tagged_ads:
        for vp in ad.value_props:
            value_props[vp] = value_props.get(vp, 0) + 1
    print(f"\nTop value props:")
    for vp, count in sorted(value_props.items(), key=lambda x: -x[1])[:5]:
        print(f"  - {vp}: {count}")
    
    # Product categories
    categories = {}
    for ad in tagged_ads:
        if ad.product_category and ad.product_category != "unknown":
            categories[ad.product_category] = categories.get(ad.product_category, 0) + 1
    if categories:
        print(f"\nProduct categories:")
        for cat, count in sorted(categories.items(), key=lambda x: -x[1])[:5]:
            print(f"  - {cat}: {count}")
    
    # Sample AdTag
    print(f"\n{'='*60}")
    print("SAMPLE AdTag (first ad):")
    print(f"{'='*60}")
    sample = tagged_ads[0]
    print(json.dumps(sample.model_dump(), indent=2))


def main():
    parser = argparse.ArgumentParser(
        description="Tag ads for a single brand and print summary (Phase 4)"
    )
    parser.add_argument(
        "brand_id",
        nargs="?",
        help="Brand ID to process (positional or use --brand-id)",
    )
    parser.add_argument(
        "--brand-id",
        dest="brand_id_flag",
        help="Brand ID to process",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path("data/raw"),
        help="Directory containing raw ad JSON files",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/tagged"),
        help="Output directory for tagged ads",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Maximum number of ads to tag",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without calling LLM",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose logging",
    )
    
    args = parser.parse_args()
    
    # Resolve brand_id from positional or flag
    brand_id = args.brand_id or args.brand_id_flag
    if not brand_id:
        parser.error("Brand ID is required (provide as positional argument or --brand-id)")
    
    # Configure logging
    logger.remove()
    level = "DEBUG" if args.verbose else "INFO"
    logger.add(sys.stderr, level=level)
    
    print(f"\n{'='*60}")
    print(f"PHASE 4: Tagging Pipeline for {brand_id}")
    print(f"{'='*60}")
    
    # Load raw ads
    logger.info(f"Loading raw ads from {args.raw_dir}")
    try:
        ads = load_raw_ads_for_brand(args.raw_dir, brand_id)
    except FileNotFoundError as e:
        logger.error(str(e))
        sys.exit(1)
    
    logger.info(f"Loaded {len(ads)} raw ads for {brand_id}")
    
    # Apply limit
    if args.limit and len(ads) > args.limit:
        logger.info(f"Limiting to first {args.limit} ads")
        ads = ads[:args.limit]
    
    if args.dry_run:
        print(f"\n[DRY RUN] Would tag {len(ads)} ads for {brand_id}")
        print(f"[DRY RUN] Would save to: {args.out / f'{brand_id}.json'}")
        print("\nSample raw ads:")
        for i, ad in enumerate(ads[:3]):
            print(f"\n  Ad {i+1}: {ad.ad_id}")
            print(f"    Format: {ad.display_format}")
            print(f"    Body: {ad.body_text[:80]}..." if len(ad.body_text) > 80 else f"    Body: {ad.body_text}")
        return
    
    # Tag ads
    logger.info(f"Starting batch tagging...")
    tagged_ads = tag_ads_batch(ads, continue_on_error=True)
    
    logger.info(f"Tagged {len(tagged_ads)}/{len(ads)} ads successfully")
    
    # Save results
    output_path = args.out / f"{brand_id}.json"
    save_tagged_ads(tagged_ads, output_path)
    logger.info(f"Saved tagged ads to {output_path}")
    
    # Print summary
    print_summary(tagged_ads, brand_id)
    
    print(f"\n{'='*60}")
    print(f"Output saved to: {output_path}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()

