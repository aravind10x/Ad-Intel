#!/usr/bin/env python
"""
Phase 7 - Generate Outreach CSV Script.

This script runs the outreach CSV generation step, producing the final
CSV with personalization lines ready for Instantly.

Usage:
    # With defaults (uses Lumiad_Hardlines_Outbound_sample.csv)
    python scripts/run_generate_outreach.py
    
    # With custom input
    python scripts/run_generate_outreach.py --input custom_brands.csv --out output.csv
    
    # Full pipeline with all options
    python scripts/run_generate_outreach.py \
        --input Lumiad_Hardlines_Outbound_sample.csv \
        --insights data/intermediate/brand_insights.json \
        --summaries data/intermediate/summaries.json \
        --out data/output/brands_with_personalization.csv \
        --show-sample
"""
import argparse
import csv
import sys
from pathlib import Path

# Add src to path for direct script execution
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from loguru import logger

from lumiad_adintel.generate_outreach_csv import (
    generate_outreach_csv,
    print_sample_row,
)


def main():
    parser = argparse.ArgumentParser(
        description="Phase 7: Generate outreach CSV with personalization lines",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    # Run with sample CSV (default)
    python scripts/run_generate_outreach.py
    
    # Run with full Hardlines CSV
    python scripts/run_generate_outreach.py --input Lumiad_Hardlines_Outbound.csv
    
    # Show a sample row with personalization
    python scripts/run_generate_outreach.py --show-sample
        """,
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("Lumiad_Hardlines_Outbound_sample.csv"),
        help="Input CSV with brand information (default: Lumiad_Hardlines_Outbound_sample.csv)",
    )
    parser.add_argument(
        "--insights",
        type=Path,
        default=Path("data/intermediate/brand_insights.json"),
        help="Path to brand_insights.json from Phase 6",
    )
    parser.add_argument(
        "--summaries",
        type=Path,
        default=Path("data/intermediate/summaries.json"),
        help="Path to summaries.json from Phase 5 (optional)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/output/brands_with_personalization.csv"),
        help="Output path for enriched CSV",
    )
    parser.add_argument(
        "--show-sample",
        action="store_true",
        help="Print a sample row with personalization after generation",
    )
    
    args = parser.parse_args()
    
    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level="INFO", format="<level>{message}</level>")
    
    # Validate input file
    if not args.input.exists():
        logger.error(f"❌ Input CSV not found: {args.input}")
        sys.exit(1)
    
    # Validate insights file
    if not args.insights.exists():
        logger.error(f"❌ Insights file not found: {args.insights}")
        logger.error("   Run Phase 6 (brand_insights) first:")
        logger.error("   python scripts/run_brand_insights.py --all")
        sys.exit(1)
    
    # Check summaries (optional)
    summaries_path = args.summaries if args.summaries.exists() else None
    if not summaries_path:
        logger.warning(f"⚠️  Summaries file not found: {args.summaries}")
        logger.warning("   Numeric metrics will be empty. Run Phase 5 to generate summaries.")
    
    print("\n" + "=" * 60)
    print("PHASE 7: GENERATE OUTREACH CSV")
    print("=" * 60)
    print(f"Input CSV:       {args.input}")
    print(f"Insights file:   {args.insights}")
    print(f"Summaries file:  {summaries_path or '(none)'}")
    print(f"Output CSV:      {args.out}")
    print("=" * 60 + "\n")
    
    try:
        result = generate_outreach_csv(
            input_csv=args.input,
            insights_json=args.insights,
            summaries_json=summaries_path,
            output_csv=args.out,
        )
        
        print("\n" + "=" * 60)
        print("✅ SUCCESS - OUTREACH CSV GENERATED")
        print("=" * 60)
        print(f"Output file:              {result['output_path']}")
        print(f"Total rows:               {result['num_rows']}")
        print(f"Rows with personalization: {result['num_with_personalization']}")
        print(f"Rows without:             {result['num_rows'] - result['num_with_personalization']}")
        print("=" * 60)
        
        # Always show sample for E2E verification
        if args.show_sample or True:  # Always show for this script
            print_sample_row(args.out)
        
        # Print preview of output
        print("\n📋 OUTPUT CSV PREVIEW (first 3 rows):")
        print("-" * 60)
        with open(args.out, "r", newline="") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                if i >= 3:
                    break
                brand = row.get("Brand", "N/A")
                has_personalization = "✅" if row.get("personalization_line") else "❌"
                print(f"  {i+1}. {brand}: {has_personalization}")
        print("-" * 60)
        
    except FileNotFoundError as e:
        logger.error(f"❌ File not found: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"❌ Error generating outreach CSV: {e}")
        raise


if __name__ == "__main__":
    main()

