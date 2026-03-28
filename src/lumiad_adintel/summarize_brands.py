"""
Brand-level aggregation and summarization.

This module provides functions to aggregate AdTag data into BrandSummary objects,
computing metrics like format percentages, dominant hooks, and value props.

Usage:
    python -m lumiad_adintel.summarize_brands --tagged-dir data/tagged --out summaries.json
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Optional

from loguru import logger

from lumiad_adintel.models import AdTag, BrandSummary


def compute_format_percentages(ad_tags: list[AdTag]) -> dict:
    """
    Compute format-related percentages from a list of AdTags.
    
    Args:
        ad_tags: List of AdTag objects
        
    Returns:
        Dictionary with pct_video, pct_static, pct_ugc_style, pct_with_human_on_screen
    """
    if not ad_tags:
        return {
            "pct_video": 0.0,
            "pct_static": 0.0,
            "pct_ugc_style": 0.0,
            "pct_with_human_on_screen": 0.0,
        }
    
    n = len(ad_tags)
    
    # Count video ads (creative_format == "video")
    video_count = sum(1 for ad in ad_tags if ad.creative_format == "video")
    
    # Count static ads (image or carousel)
    static_count = sum(
        1 for ad in ad_tags 
        if ad.creative_format in ("image", "carousel")
    )
    
    # Count UGC-style ads
    ugc_count = sum(1 for ad in ad_tags if ad.is_ugc_style)
    
    # Count ads with human faces
    human_count = sum(1 for ad in ad_tags if ad.has_human_face)
    
    return {
        "pct_video": video_count / n,
        "pct_static": static_count / n,
        "pct_ugc_style": ugc_count / n,
        "pct_with_human_on_screen": human_count / n,
    }


def compute_dominant_hooks(ad_tags: list[AdTag], top_n: int = 5) -> list[dict]:
    """
    Compute dominant hook types with their shares, ordered by frequency.
    
    Args:
        ad_tags: List of AdTag objects
        top_n: Maximum number of hook types to return
        
    Returns:
        List of dicts like [{"hook_type": "discount_first", "share": 0.6}, ...]
    """
    if not ad_tags:
        return []
    
    n = len(ad_tags)
    hook_counts = Counter(ad.hook_type for ad in ad_tags)
    
    # Sort by count (descending), then by hook_type for stable ordering
    sorted_hooks = sorted(
        hook_counts.items(),
        key=lambda x: (-x[1], x[0])
    )
    
    return [
        {"hook_type": hook_type, "share": count / n}
        for hook_type, count in sorted_hooks[:top_n]
    ]


def compute_dominant_value_props(
    ad_tags: list[AdTag], 
    top_n: int = 5,
    exclude_unknown: bool = False
) -> list[dict]:
    """
    Compute dominant value propositions with their shares, ordered by frequency.
    
    Uses primary_value_prop from each AdTag.
    
    Args:
        ad_tags: List of AdTag objects
        top_n: Maximum number of value props to return
        exclude_unknown: If True, exclude "unknown" value props from calculation
        
    Returns:
        List of dicts like [{"value_prop": "price", "share": 0.5}, ...]
    """
    if not ad_tags:
        return []
    
    # Filter out unknown if requested
    if exclude_unknown:
        filtered_ads = [ad for ad in ad_tags if ad.primary_value_prop != "unknown"]
        if not filtered_ads:
            return []
        n = len(filtered_ads)
        value_counts = Counter(ad.primary_value_prop for ad in filtered_ads)
    else:
        n = len(ad_tags)
        value_counts = Counter(ad.primary_value_prop for ad in ad_tags)
    
    # Sort by count (descending), then by value_prop for stable ordering
    sorted_props = sorted(
        value_counts.items(),
        key=lambda x: (-x[1], x[0])
    )
    
    return [
        {"value_prop": value_prop, "share": count / n}
        for value_prop, count in sorted_props[:top_n]
    ]


def aggregate_brand_summary(
    brand_id: str,
    brand_name: str,
    ad_tags: list[AdTag],
    period_start: str,
    period_end: str,
    num_active_ads: Optional[int] = None,
) -> BrandSummary:
    """
    Aggregate AdTags into a BrandSummary.
    
    Args:
        brand_id: Brand identifier
        brand_name: Brand display name
        ad_tags: List of AdTag objects for this brand
        period_start: Start of analysis period (ISO date string)
        period_end: End of analysis period (ISO date string)
        num_active_ads: Number of currently active ads (if known)
        
    Returns:
        BrandSummary with computed metrics
    """
    num_ads_sampled = len(ad_tags)
    
    # If num_active_ads not provided, default to num_ads_sampled
    if num_active_ads is None:
        num_active_ads = num_ads_sampled
    
    # Compute format percentages
    format_pcts = compute_format_percentages(ad_tags)
    
    # Compute dominant patterns
    dominant_hooks = compute_dominant_hooks(ad_tags)
    dominant_value_props = compute_dominant_value_props(ad_tags)
    
    return BrandSummary(
        brand_id=brand_id,
        brand_name=brand_name,
        period_start=period_start,
        period_end=period_end,
        num_ads_sampled=num_ads_sampled,
        num_active_ads=num_active_ads,
        pct_video=format_pcts["pct_video"],
        pct_static=format_pcts["pct_static"],
        pct_ugc_style=format_pcts["pct_ugc_style"],
        pct_with_human_on_screen=format_pcts["pct_with_human_on_screen"],
        dominant_hook_types=dominant_hooks,
        dominant_value_props=dominant_value_props,
    )


def load_tagged_ads_for_brand(tagged_dir: Path, brand_id: str) -> list[AdTag]:
    """
    Load tagged ads from JSON file for a brand.
    
    Args:
        tagged_dir: Directory containing tagged JSON files
        brand_id: Brand identifier
        
    Returns:
        List of AdTag instances
        
    Raises:
        FileNotFoundError: If no tagged file exists for the brand
    """
    tagged_file = tagged_dir / f"{brand_id}.json"
    
    if not tagged_file.exists():
        raise FileNotFoundError(f"No tagged file found for brand {brand_id} at {tagged_file}")
    
    with open(tagged_file) as f:
        data = json.load(f)
    
    return [AdTag(**ad_data) for ad_data in data]


def save_brand_summaries(
    summaries: dict[str, BrandSummary], 
    output_path: Path
):
    """
    Save brand summaries to JSON file.
    
    Args:
        summaries: Dictionary mapping brand_id to BrandSummary
        output_path: Path to output file
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Convert to JSON-serializable dict
    data = {
        brand_id: summary.model_dump()
        for brand_id, summary in summaries.items()
    }
    
    with open(output_path, "w") as f:
        json.dump(data, f, indent=2)
    
    logger.info(f"Saved {len(summaries)} brand summaries to {output_path}")


def get_brand_name_from_tagged(ad_tags: list[AdTag]) -> str:
    """
    Extract brand name from tagged ads (uses brand_id as fallback).
    
    In a full implementation, this would look up the brand name from
    the input CSV or a brand metadata file.
    """
    if ad_tags:
        # Use brand_id with title case as display name
        return ad_tags[0].brand_id.replace("_", " ").title()
    return "Unknown Brand"


def summarize_brands(
    tagged_dir: Path,
    output_path: Path,
    brand_ids: Optional[list[str]] = None,
    period_start: Optional[str] = None,
    period_end: Optional[str] = None,
) -> dict[str, BrandSummary]:
    """
    Summarize all brands in the tagged directory.
    
    Args:
        tagged_dir: Directory containing tagged JSON files
        output_path: Path to output summaries.json
        brand_ids: Optional list of specific brand IDs to process
        period_start: Analysis period start (ISO date), auto-detected if not provided
        period_end: Analysis period end (ISO date), auto-detected if not provided
        
    Returns:
        Dictionary mapping brand_id to BrandSummary
    """
    from datetime import date
    
    # Auto-detect period if not provided
    if not period_end:
        period_end = date.today().isoformat()
    if not period_start:
        # Default to 90 days ago
        from datetime import timedelta
        period_start = (date.today() - timedelta(days=90)).isoformat()
    
    # Find all brand files
    if brand_ids:
        brand_files = [tagged_dir / f"{bid}.json" for bid in brand_ids]
        brand_files = [f for f in brand_files if f.exists()]
    else:
        brand_files = list(tagged_dir.glob("*.json"))
    
    summaries = {}
    
    for brand_file in brand_files:
        brand_id = brand_file.stem
        
        try:
            ad_tags = load_tagged_ads_for_brand(tagged_dir, brand_id)
            brand_name = get_brand_name_from_tagged(ad_tags)
            
            summary = aggregate_brand_summary(
                brand_id=brand_id,
                brand_name=brand_name,
                ad_tags=ad_tags,
                period_start=period_start,
                period_end=period_end,
            )
            
            summaries[brand_id] = summary
            logger.info(f"Summarized {brand_id}: {summary.num_ads_sampled} ads")
            
        except Exception as e:
            logger.error(f"Failed to summarize brand {brand_id}: {e}")
            continue
    
    # Save summaries
    save_brand_summaries(summaries, output_path)
    
    return summaries


def main():
    """Main entry point for brand summarization."""
    parser = argparse.ArgumentParser(
        description="Aggregate tagged ads into brand summaries"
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
        "--brand-id",
        type=str,
        action="append",
        dest="brand_ids",
        help="Specific brand(s) to process (can be repeated)",
    )
    parser.add_argument(
        "--period-start",
        type=str,
        help="Analysis period start (ISO date, e.g., 2025-08-01)",
    )
    parser.add_argument(
        "--period-end",
        type=str,
        help="Analysis period end (ISO date, e.g., 2025-11-01)",
    )
    
    args = parser.parse_args()
    
    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level="INFO")
    
    logger.info(f"Starting brand summarization from {args.tagged_dir}")
    
    summaries = summarize_brands(
        tagged_dir=args.tagged_dir,
        output_path=args.out,
        brand_ids=args.brand_ids,
        period_start=args.period_start,
        period_end=args.period_end,
    )
    
    logger.info(f"Summarized {len(summaries)} brands to {args.out}")


if __name__ == "__main__":
    main()
