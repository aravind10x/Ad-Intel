#!/usr/bin/env python3
"""
Sanity check script for Phase 3: Tag a single ad and display the result.

This script loads a real ad from the raw data directory, tags it using the LLM,
and prints both the input and output for human verification.

Usage:
    python scripts/test_tag_single_ad.py
    python scripts/test_tag_single_ad.py --brand-id bowflex --ad-index 2
    
Requires:
    - Azure OpenAI credentials in .env or environment variables
    - Raw ad data in data/raw/ directory
"""
import argparse
import json
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from loguru import logger
from lumiad_adintel.tag_ads import test_single_ad_tagging


def main():
    parser = argparse.ArgumentParser(
        description="Test tagging a single ad (Phase 3 sanity check)"
    )
    parser.add_argument(
        "--brand-id",
        type=str,
        default="bowflex",
        help="Brand ID to test (default: bowflex)",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=Path(__file__).parent.parent / "data" / "raw",
        help="Directory containing raw ad JSON files",
    )
    parser.add_argument(
        "--ad-index",
        type=int,
        default=0,
        help="Index of ad to tag (default: 0 = first ad)",
    )
    
    args = parser.parse_args()
    
    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level="INFO", format="{time:HH:mm:ss} | {level} | {message}")
    
    print("\n" + "=" * 70)
    print("  PHASE 3 SANITY CHECK: Single Ad Tagging")
    print("=" * 70)
    print(f"Brand: {args.brand_id}")
    print(f"Ad Index: {args.ad_index}")
    print(f"Raw Dir: {args.raw_dir}")
    
    try:
        result = test_single_ad_tagging(
            brand_id=args.brand_id,
            raw_dir=args.raw_dir,
            ad_index=args.ad_index,
        )
        
        if result:
            print("\n" + "=" * 70)
            print("  ✓ SUCCESS: Ad tagged successfully!")
            print("=" * 70)
            print("\nPlease verify the tagged output makes sense:")
            print("- Does hook_type match the ad's opening angle?")
            print("- Does message_style reflect the ad's approach?")
            print("- Are the value_props reasonable for this product?")
            print("- Is the product_category sensible?")
            return 0
        else:
            print("\n✗ FAILED: No result returned")
            return 1
            
    except FileNotFoundError as e:
        print(f"\n✗ FAILED: {e}")
        print("\nMake sure you have raw ad data in the data/raw/ directory.")
        print("You can fetch ads using: python -m lumiad_adintel.fetch_ads --page-id <page_id>")
        return 1
    except Exception as e:
        print(f"\n✗ FAILED: {e}")
        logger.exception("Tagging failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())

