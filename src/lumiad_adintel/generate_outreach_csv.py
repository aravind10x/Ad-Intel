"""
Generate outreach CSV with personalization lines.

This module produces the final CSV for downstream outreach tooling by:
1. Loading the original input CSV with brand information
2. Loading brand insights (personalization lines and bullets)
3. Optionally loading brand summaries for numeric metrics
4. Merging all data on brand_id
5. Writing the enriched output CSV

Usage:
    python -m lumiad_adintel.generate_outreach_csv \
        --input brands.csv \
        --insights brand_insights.json \
        --summaries summaries.json \
        --out brands_with_personalization.csv
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Optional

from loguru import logger


def normalize_brand_id(brand_name: str) -> str:
    """
    Normalize a brand name to create a consistent brand_id for matching.
    
    - Converts to lowercase
    - Replaces whitespace and special characters with underscores
    - Removes consecutive underscores
    
    Args:
        brand_name: The brand name to normalize (e.g., "Bowflex", "Test Brand")
        
    Returns:
        Normalized brand_id (e.g., "bowflex", "test_brand")
    """
    if not brand_name:
        return ""
    
    # Convert to lowercase
    normalized = brand_name.lower()
    
    # Replace whitespace and common separators with underscore
    normalized = re.sub(r"[\s\-\.]+", "_", normalized)
    
    # Remove any remaining non-alphanumeric characters (except underscore)
    normalized = re.sub(r"[^a-z0-9_]", "", normalized)
    
    # Remove consecutive underscores
    normalized = re.sub(r"_+", "_", normalized)
    
    # Remove leading/trailing underscores
    normalized = normalized.strip("_")
    
    return normalized


def load_insights(insights_path: Path) -> dict:
    """
    Load brand insights from JSON file.
    
    Args:
        insights_path: Path to brand_insights.json
        
    Returns:
        Dict mapping brand_id to insights (insight_bullets, personalization_line)
        
    Raises:
        FileNotFoundError: If insights file doesn't exist
    """
    if not insights_path.exists():
        raise FileNotFoundError(f"Insights file not found: {insights_path}")
    
    with open(insights_path, "r") as f:
        return json.load(f)


def load_summaries(summaries_path: Optional[Path]) -> dict:
    """
    Load brand summaries from JSON file (optional).
    
    Args:
        summaries_path: Path to summaries.json (can be None)
        
    Returns:
        Dict mapping brand_id to summary data, or empty dict if file doesn't exist
    """
    if summaries_path is None:
        return {}
    
    if not summaries_path.exists():
        logger.warning(f"Summaries file not found: {summaries_path}")
        return {}
    
    with open(summaries_path, "r") as f:
        return json.load(f)


def merge_insights_with_csv(
    csv_data: list[dict],
    insights: dict,
    summaries: dict,
) -> list[dict]:
    """
    Merge brand insights and summaries into CSV row data.
    
    Args:
        csv_data: List of dicts representing CSV rows
        insights: Dict mapping brand_id to insights
        summaries: Dict mapping brand_id to summary data
        
    Returns:
        List of enriched row dicts with new columns added
    """
    enriched_rows = []
    
    for row in csv_data:
        # Copy original row
        enriched_row = dict(row)
        
        # Get brand name and normalize to brand_id
        brand_name = row.get("Brand", "")
        brand_id = normalize_brand_id(brand_name)
        
        # Get insights for this brand
        brand_insights = insights.get(brand_id, {})
        brand_summary = summaries.get(brand_id, {})
        
        # Add personalization columns
        insight_bullets_list = brand_insights.get("insight_bullets", [])
        enriched_row["insight_bullets"] = "\n".join(insight_bullets_list) if insight_bullets_list else ""
        enriched_row["personalization_line"] = brand_insights.get("personalization_line", "")
        
        # Add summary columns (optional metrics)
        enriched_row["ad_sample_count"] = brand_summary.get("num_ads_sampled")
        enriched_row["pct_ugc_style"] = brand_summary.get("pct_ugc_style")
        enriched_row["approx_catalog_coverage_pct"] = brand_summary.get("approx_catalog_coverage_pct")
        
        enriched_rows.append(enriched_row)
    
    return enriched_rows


def generate_outreach_csv(
    input_csv: Path,
    insights_json: Path,
    summaries_json: Optional[Path],
    output_csv: Path,
) -> dict:
    """
    Generate outreach CSV with personalization lines.
    
    This is the main entry point. It:
    1. Loads the original input CSV
    2. Loads brand insights
    3. Optionally loads summaries
    4. Merges the data
    5. Writes the output CSV
    
    Args:
        input_csv: Path to original input CSV
        insights_json: Path to brand_insights.json
        summaries_json: Optional path to summaries.json
        output_csv: Path for output CSV
        
    Returns:
        Dict with stats:
        - num_rows: Total number of rows in output
        - num_with_personalization: Number of rows with personalization lines
        - output_path: Path to output file
    """
    logger.info(f"Loading input CSV: {input_csv}")
    
    # Load input CSV
    with open(input_csv, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        original_fieldnames = reader.fieldnames or []
        csv_data = list(reader)
    
    logger.info(f"Loaded {len(csv_data)} rows from input CSV")
    
    # Load insights
    logger.info(f"Loading insights: {insights_json}")
    insights = load_insights(insights_json)
    logger.info(f"Loaded insights for {len(insights)} brands")
    
    # Load summaries (optional)
    summaries = load_summaries(summaries_json)
    if summaries:
        logger.info(f"Loaded summaries for {len(summaries)} brands")
    
    # Merge data
    enriched_data = merge_insights_with_csv(csv_data, insights, summaries)
    
    # Prepare output fieldnames (original + new columns)
    new_columns = [
        "insight_bullets",
        "personalization_line",
        "ad_sample_count",
        "pct_ugc_style",
        "approx_catalog_coverage_pct",
    ]
    output_fieldnames = list(original_fieldnames) + new_columns
    
    # Write output CSV
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=output_fieldnames, extrasaction="ignore")
        writer.writeheader()
        
        for row in enriched_data:
            # Convert None to empty string for CSV output
            cleaned_row = {
                k: ("" if v is None else v) for k, v in row.items()
            }
            writer.writerow(cleaned_row)
    
    # Calculate stats
    num_with_personalization = sum(
        1 for row in enriched_data if row.get("personalization_line")
    )
    
    result = {
        "num_rows": len(enriched_data),
        "num_with_personalization": num_with_personalization,
        "output_path": str(output_csv),
    }
    
    logger.info(f"Wrote {result['num_rows']} rows to {output_csv}")
    logger.info(f"  - {num_with_personalization} rows with personalization lines")
    logger.info(f"  - {result['num_rows'] - num_with_personalization} rows without personalization")
    
    return result


def print_sample_row(output_csv: Path):
    """
    Print a sample row from the output CSV.
    
    Args:
        output_csv: Path to the generated output CSV
    """
    with open(output_csv, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get("personalization_line"):
                print("\n" + "=" * 60)
                print("SAMPLE ROW WITH PERSONALIZATION")
                print("=" * 60)
                print(f"Brand: {row.get('Brand', 'N/A')}")
                print(f"Brand_ID: {row.get('Brand_ID', 'N/A')}")
                print(f"Description: {row.get('Description', 'N/A')[:60]}...")
                print(f"\nAd Sample Count: {row.get('ad_sample_count', 'N/A')}")
                print(f"UGC Style %: {row.get('pct_ugc_style', 'N/A')}")
                print(f"\nInsight Bullets:")
                bullets = row.get("insight_bullets", "")
                if bullets:
                    for bullet in bullets.split("\n"):
                        print(f"  {bullet}")
                else:
                    print("  (none)")
                print(f"\nPersonalization Line:")
                print(f"  {row.get('personalization_line', 'N/A')}")
                print("=" * 60)
                return
    
    print("\nNo rows with personalization found.")


def main():
    """Main entry point for outreach CSV generation."""
    parser = argparse.ArgumentParser(
        description="Generate outreach CSV with personalization lines"
    )
    parser.add_argument(
        "--input",
        type=Path,
        required=True,
        help="Path to input CSV with brand information",
    )
    parser.add_argument(
        "--insights",
        type=Path,
        required=True,
        help="Path to brand_insights.json",
    )
    parser.add_argument(
        "--summaries",
        type=Path,
        default=None,
        help="Optional path to summaries.json",
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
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
    logger.add(sys.stderr, level="INFO")
    
    # Validate inputs
    if not args.input.exists():
        logger.error(f"Input CSV not found: {args.input}")
        sys.exit(1)
    
    if not args.insights.exists():
        logger.error(f"Insights file not found: {args.insights}")
        sys.exit(1)
    
    # Generate outreach CSV
    result = generate_outreach_csv(
        input_csv=args.input,
        insights_json=args.insights,
        summaries_json=args.summaries,
        output_csv=args.out,
    )
    
    print(f"\nOutput file: {result['output_path']}")
    print(f"Total rows: {result['num_rows']}")
    print(f"Rows with personalization: {result['num_with_personalization']}")
    
    if args.show_sample:
        print_sample_row(args.out)


if __name__ == "__main__":
    main()
