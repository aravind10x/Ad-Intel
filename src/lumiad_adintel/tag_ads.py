"""
LLM-based ad tagging pipeline.

This module provides the entry point for batch tagging ads with LLM-derived
creative intelligence tags (hooks, value props, message styles, etc.).

Usage:
    python -m lumiad_adintel.tag_ads --raw-dir data/raw --out data/tagged
    
For single-ad testing:
    python -m lumiad_adintel.tag_ads --test-single --brand-id bowflex
"""
import argparse
import json
import sys
from pathlib import Path

from loguru import logger

from lumiad_adintel.llm_client import tag_ad, tag_ads_batch, derive_ad_creative_format, extract_media_for_vision
from lumiad_adintel.models import AdRaw, AdTag
from lumiad_adintel.searchapi_client import normalize_ads


def load_raw_ads_for_brand(raw_dir: Path, brand_id: str) -> list[AdRaw]:
    """
    Load raw ads from JSON file for a brand.
    
    Args:
        raw_dir: Directory containing raw JSON files
        brand_id: Brand identifier
        
    Returns:
        List of AdRaw instances
    """
    raw_file = raw_dir / f"{brand_id}_raw.json"
    
    if not raw_file.exists():
        # Try without _raw suffix
        raw_file = raw_dir / f"{brand_id}.json"
        
    if not raw_file.exists():
        raise FileNotFoundError(f"No raw file found for brand {brand_id} in {raw_dir}")
    
    with open(raw_file) as f:
        response_json = json.load(f)
    
    return normalize_ads(response_json, brand_id)


def save_tagged_ads(tagged_ads: list[AdTag], output_path: Path):
    """
    Save tagged ads to JSON file.
    
    Args:
        tagged_ads: List of AdTag instances
        output_path: Path to output file
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, "w") as f:
        json.dump(
            [tag.model_dump() for tag in tagged_ads],
            f,
            indent=2,
        )
    
    logger.info(f"Saved {len(tagged_ads)} tagged ads to {output_path}")


def test_single_ad_tagging(brand_id: str, raw_dir: Path, ad_index: int = 0):
    """
    Test tagging a single ad for sanity checking.
    
    This is useful for manual verification.
    
    Args:
        brand_id: Brand to test
        raw_dir: Directory containing raw JSON files
        ad_index: Index of ad to tag (default: first ad)
    """
    logger.info(f"Testing single ad tagging for brand: {brand_id}")
    
    # Load raw ads
    ads = load_raw_ads_for_brand(raw_dir, brand_id)
    
    if not ads:
        logger.error(f"No ads found for brand {brand_id}")
        return
    
    if ad_index >= len(ads):
        logger.warning(f"Ad index {ad_index} out of range, using index 0")
        ad_index = 0
    
    ad_raw = ads[ad_index]
    
    # Print input
    print("\n" + "=" * 60)
    print("INPUT: AdRaw")
    print("=" * 60)
    print(f"ad_id: {ad_raw.ad_id}")
    print(f"brand_id: {ad_raw.brand_id}")
    print(f"page_name: {ad_raw.page_name}")
    print(f"display_format: {ad_raw.display_format}")
    print(f"is_active: {ad_raw.is_active}")
    print(f"body_text: {ad_raw.body_text[:200]}..." if len(ad_raw.body_text) > 200 else f"body_text: {ad_raw.body_text}")
    print(f"headline: {ad_raw.headline}")
    print(f"cta_type: {ad_raw.cta_type}")
    print(f"link_url: {ad_raw.link_url}")
    print(f"video_urls: {len(ad_raw.video_urls)} video(s)")
    print(f"image_urls: {len(ad_raw.image_urls)} image(s)")
    print(f"video_preview_urls: {len(ad_raw.video_preview_urls)} preview(s)")
    print(f"is_dco: {ad_raw.is_dco}")
    
    # Derive creative format
    creative_format = derive_ad_creative_format(ad_raw)
    print(f"Derived creative_format: {creative_format}")
    
    # Extract images for vision
    vision_images = extract_media_for_vision(ad_raw, creative_format)
    print(f"Images for vision: {len(vision_images)}")
    for i, url in enumerate(vision_images[:3]):
        # Show truncated URL for readability
        short_url = url[:80] + "..." if len(url) > 80 else url
        print(f"  [{i+1}] {short_url}")
    
    # Tag the ad
    print("\n" + "=" * 60)
    print("Calling LLM to tag ad...")
    print("=" * 60)
    
    try:
        ad_tag = tag_ad(ad_raw)
        
        print("\n" + "=" * 60)
        print("OUTPUT: AdTag")
        print("=" * 60)
        print(json.dumps(ad_tag.model_dump(), indent=2))
        
        print("\n" + "=" * 60)
        print("KEY INSIGHTS:")
        print("=" * 60)
        print(f"- Hook Type: {ad_tag.hook_type}")
        print(f"- Hook Excerpt: {ad_tag.hook_text_excerpt}")
        print(f"- Message Style: {ad_tag.message_style}")
        print(f"- Primary Value Prop: {ad_tag.primary_value_prop}")
        print(f"- Emotional Tone: {ad_tag.emotional_tone}")
        print(f"- Product Category: {ad_tag.product_category}")
        print(f"- Topic Tags: {ad_tag.topic_tags}")
        print(f"- Mentions Discount: {ad_tag.mentions_discount}")
        print(f"- Mentions Social Proof: {ad_tag.mentions_social_proof}")
        print(f"- Mentions Urgency: {ad_tag.mentions_urgency}")
        
        return ad_tag
        
    except Exception as e:
        logger.error(f"Failed to tag ad: {e}")
        raise


def main():
    """Main entry point for ad tagging."""
    parser = argparse.ArgumentParser(
        description="Tag ads with LLM-derived creative intelligence"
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
        "--brand-id",
        type=str,
        help="Specific brand to process (if not provided, process all)",
    )
    parser.add_argument(
        "--test-single",
        action="store_true",
        help="Test mode: tag a single ad and print the result",
    )
    parser.add_argument(
        "--ad-index",
        type=int,
        default=0,
        help="Index of ad to tag in test mode",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=50,
        help="Maximum number of ads to tag per brand",
    )
    
    args = parser.parse_args()
    
    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level="INFO")
    
    if args.test_single:
        if not args.brand_id:
            parser.error("--brand-id is required for --test-single mode")
        test_single_ad_tagging(args.brand_id, args.raw_dir, args.ad_index)
        return
    
    # Batch processing
    logger.info(f"Starting batch tagging from {args.raw_dir} to {args.out}")
    
    if args.brand_id:
        brand_ids = [args.brand_id]
    else:
        # Find all brand files
        brand_ids = [
            f.stem.replace("_raw", "")
            for f in args.raw_dir.glob("*_raw.json")
        ]
        if not brand_ids:
            brand_ids = [f.stem for f in args.raw_dir.glob("*.json")]
    
    for brand_id in brand_ids:
        logger.info(f"Processing brand: {brand_id}")
        
        try:
            ads = load_raw_ads_for_brand(args.raw_dir, brand_id)
            
            # Limit ads if specified
            if args.limit and len(ads) > args.limit:
                logger.info(f"Limiting to first {args.limit} ads (total: {len(ads)})")
                ads = ads[:args.limit]
            
            if not ads:
                logger.warning(f"No ads found for {brand_id}")
                continue
            
            # Tag ads
            tagged = tag_ads_batch(ads, continue_on_error=True)
            
            # Save results
            output_path = args.out / f"{brand_id}.json"
            save_tagged_ads(tagged, output_path)
            
        except Exception as e:
            logger.error(f"Failed to process brand {brand_id}: {e}")
            continue
    
    logger.info("Batch tagging complete")


if __name__ == "__main__":
    main()
