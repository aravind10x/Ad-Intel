"""
Brand insights and personalization generation.

This module orchestrates the generation of brand-level insights and
personalization lines by combining BrandSummary data with representative
example ads and calling the LLM.

Usage:
    python -m lumiad_adintel.brand_insights --brand-id bowflex
    python -m lumiad_adintel.brand_insights --all --out insights.json
"""
import argparse
import json
import random
import sys
from pathlib import Path
from typing import Optional

from loguru import logger

from lumiad_adintel.models import AdRaw, AdTag, BrandSummary
from lumiad_adintel.llm_client import generate_brand_insights_and_personalization


def select_representative_ads(
    raw_ads: list[AdRaw],
    ad_tags: list[AdTag],
    max_ads: int = 5,
) -> list[dict]:
    """
    Select representative ads for insights generation.
    
    Tries to select a diverse mix by:
    1. Prioritizing different hook types
    2. Including both UGC and non-UGC if available
    3. Including different creative formats if available
    
    Args:
        raw_ads: List of AdRaw objects
        ad_tags: List of AdTag objects (must align with raw_ads by ad_id)
        max_ads: Maximum number of ads to select
        
    Returns:
        List of dicts with 'raw' and 'tags' keys
    """
    if not raw_ads or not ad_tags:
        return []
    
    # Create lookup from ad_id to raw
    raw_by_id = {ad.ad_id: ad for ad in raw_ads}
    
    # Create pairs
    pairs = []
    for tag in ad_tags:
        if tag.ad_id in raw_by_id:
            pairs.append({
                "ad_id": tag.ad_id,
                "raw": raw_by_id[tag.ad_id],
                "tag": tag,
            })
    
    if not pairs:
        return []
    
    # If we have fewer than max_ads, return all
    if len(pairs) <= max_ads:
        return [
            {
                "raw": _raw_to_dict(p["raw"]),
                "tags": _tag_to_dict(p["tag"]),
            }
            for p in pairs
        ]
    
    # Try to get diversity by hook type
    selected = []
    hook_types_seen = set()
    
    # First pass: one of each hook type
    for p in pairs:
        if p["tag"].hook_type not in hook_types_seen:
            selected.append(p)
            hook_types_seen.add(p["tag"].hook_type)
            if len(selected) >= max_ads:
                break
    
    # Second pass: fill remaining with variety (UGC vs non-UGC, formats)
    if len(selected) < max_ads:
        remaining = [p for p in pairs if p not in selected]
        
        # Prioritize UGC if we don't have any
        has_ugc = any(p["tag"].is_ugc_style for p in selected)
        if not has_ugc:
            ugc_ads = [p for p in remaining if p["tag"].is_ugc_style]
            if ugc_ads:
                selected.append(ugc_ads[0])
                remaining.remove(ugc_ads[0])
        
        # Fill with random from remaining
        random.shuffle(remaining)
        while len(selected) < max_ads and remaining:
            selected.append(remaining.pop(0))
    
    return [
        {
            "raw": _raw_to_dict(p["raw"]),
            "tags": _tag_to_dict(p["tag"]),
        }
        for p in selected
    ]


def _raw_to_dict(raw: AdRaw) -> dict:
    """Convert AdRaw to dict for prompt."""
    return {
        "body_text": raw.body_text,
        "headline": raw.headline,
        "cta_type": raw.cta_type,
        "display_format": raw.display_format,
        "link_url": raw.link_url,
    }


def _tag_to_dict(tag: AdTag) -> dict:
    """Convert AdTag to dict for prompt."""
    return {
        "creative_format": tag.creative_format,
        "is_ugc_style": tag.is_ugc_style,
        "has_human_face": tag.has_human_face,
        "num_people_visible": tag.num_people_visible,
        "has_on_screen_text": tag.has_on_screen_text,
        "hook_type": tag.hook_type,
        "hook_text_excerpt": tag.hook_text_excerpt,
        "message_style": tag.message_style,
        "value_props": tag.value_props,
        "primary_value_prop": tag.primary_value_prop,
        "emotional_tone": tag.emotional_tone,
        "product_category": tag.product_category,
        "topic_tags": tag.topic_tags,
        "mentions_discount": tag.mentions_discount,
        "mentions_social_proof": tag.mentions_social_proof,
        "mentions_urgency": tag.mentions_urgency,
    }


def generate_insights_for_brand(
    brand_id: str,
    tagged_dir: Path,
    raw_dir: Path,
    summaries_file: Path,
    max_example_ads: int = 5,
) -> Optional[dict]:
    """
    Generate insights for a single brand.
    
    Args:
        brand_id: Brand identifier
        tagged_dir: Directory containing tagged ad JSON files
        raw_dir: Directory containing raw ad JSON files
        summaries_file: Path to summaries.json
        max_example_ads: Maximum number of example ads to include
        
    Returns:
        Dict with insight_bullets and personalization_line, or None if failed
    """
    from lumiad_adintel.summarize_brands import load_tagged_ads_for_brand
    from lumiad_adintel.tag_ads import load_raw_ads_for_brand
    
    # Load BrandSummary
    with open(summaries_file) as f:
        summaries_data = json.load(f)
    
    if brand_id not in summaries_data:
        logger.error(f"Brand {brand_id} not found in summaries")
        return None
    
    summary = BrandSummary(**summaries_data[brand_id])
    
    # Load ads
    try:
        ad_tags = load_tagged_ads_for_brand(tagged_dir, brand_id)
        raw_ads = load_raw_ads_for_brand(raw_dir, brand_id)
    except FileNotFoundError as e:
        logger.error(str(e))
        return None
    
    # Select representative ads
    example_ads = select_representative_ads(raw_ads, ad_tags, max_ads=max_example_ads)
    
    if not example_ads:
        logger.warning(f"No example ads available for {brand_id}")
        return None
    
    logger.info(f"Selected {len(example_ads)} representative ads for {brand_id}")
    
    # Generate insights
    try:
        result = generate_brand_insights_and_personalization(summary, example_ads)
        return result
    except Exception as e:
        logger.error(f"Failed to generate insights for {brand_id}: {e}")
        return None


def save_brand_insights(insights: dict, output_path: Path):
    """
    Save brand insights to JSON file.
    
    Args:
        insights: Dict mapping brand_id to insights dict
        output_path: Path to output file
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, "w") as f:
        json.dump(insights, f, indent=2)
    
    logger.info(f"Saved {len(insights)} brand insights to {output_path}")


def load_brand_insights(input_path: Path) -> dict:
    """
    Load brand insights from JSON file.
    
    Args:
        input_path: Path to insights JSON file
        
    Returns:
        Dict mapping brand_id to insights dict
    """
    with open(input_path) as f:
        return json.load(f)


def generate_all_insights(
    tagged_dir: Path,
    raw_dir: Path,
    summaries_file: Path,
    output_path: Path,
    brand_ids: Optional[list[str]] = None,
) -> dict:
    """
    Generate insights for all brands (or specified brands).
    
    Args:
        tagged_dir: Directory containing tagged ad JSON files
        raw_dir: Directory containing raw ad JSON files  
        summaries_file: Path to summaries.json
        output_path: Path to save insights.json
        brand_ids: Optional list of specific brand IDs to process
        
    Returns:
        Dict mapping brand_id to insights dict
    """
    # Load summaries to get brand list
    with open(summaries_file) as f:
        summaries_data = json.load(f)
    
    if brand_ids:
        brands_to_process = brand_ids
    else:
        brands_to_process = list(summaries_data.keys())
    
    insights = {}
    
    for brand_id in brands_to_process:
        logger.info(f"Generating insights for {brand_id}...")
        
        result = generate_insights_for_brand(
            brand_id=brand_id,
            tagged_dir=tagged_dir,
            raw_dir=raw_dir,
            summaries_file=summaries_file,
        )
        
        if result:
            insights[brand_id] = result
    
    # Save results
    save_brand_insights(insights, output_path)
    
    return insights


def main():
    """Main entry point for brand insights generation."""
    parser = argparse.ArgumentParser(
        description="Generate brand insights and personalization lines"
    )
    parser.add_argument(
        "--brand-id",
        type=str,
        action="append",
        dest="brand_ids",
        help="Specific brand(s) to process (can be repeated)",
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
        help="Path to summaries.json",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/intermediate/brand_insights.json"),
        help="Output path for insights JSON",
    )
    
    args = parser.parse_args()
    
    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level="INFO")
    
    if not args.brand_ids and not args.all:
        parser.error("Specify --brand-id or use --all")
    
    if not args.summaries.exists():
        logger.error(f"Summaries file not found: {args.summaries}")
        logger.error("Run summarize_brands first")
        sys.exit(1)
    
    insights = generate_all_insights(
        tagged_dir=args.tagged_dir,
        raw_dir=args.raw_dir,
        summaries_file=args.summaries,
        output_path=args.out,
        brand_ids=args.brand_ids,
    )
    
    logger.info(f"Generated insights for {len(insights)} brands")


if __name__ == "__main__":
    main()
