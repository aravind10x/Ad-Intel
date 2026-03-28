#!/usr/bin/env python
"""
Test normalization with saved raw response (no API call needed).
"""
import sys
import json
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from lumiad_adintel.searchapi_client import normalize_ads, derive_creative_format


def main():
    raw_file = Path(__file__).parent.parent / "data" / "raw" / "bowflex_raw.json"
    
    if not raw_file.exists():
        print(f"❌ Raw file not found: {raw_file}")
        return
    
    with open(raw_file) as f:
        response = json.load(f)
    
    print(f"📦 Re-normalizing saved Bowflex response")
    print("=" * 60)
    
    ads = normalize_ads(response, brand_id="bowflex")
    print(f"✅ Normalized {len(ads)} ads")
    
    # Print improved details
    print(f"\n📊 Sample ads (first 5):")
    for i, ad in enumerate(ads[:5]):
        has_video = len(ad.video_urls) > 0
        has_image = len(ad.image_urls) > 0
        # Count cards from raw data for accurate format derivation
        num_cards = len(ad.image_urls) if not has_video else 0
        creative_format = derive_creative_format(
            ad.display_format, 
            has_video=has_video, 
            num_cards=num_cards, 
            has_image=has_image
        )
        
        print(f"\n  Ad {i+1}:")
        print(f"    ID: {ad.ad_id}")
        print(f"    Display Format: {ad.display_format}")
        print(f"    Creative Format: {creative_format}")
        print(f"    Is DCO: {ad.is_dco}")
        print(f"    Is Catalog Template: {ad.is_catalog_template}")
        print(f"    Active: {ad.is_active}")
        print(f"    CTA: {ad.cta_type}")
        print(f"    Body (first 100 chars): {ad.body_text[:100]}..." if len(ad.body_text) > 100 else f"    Body: {ad.body_text}")
        print(f"    Headline: {ad.headline}")
        print(f"    Images: {len(ad.image_urls)}, Videos: {len(ad.video_urls)}")
    
    # Summary stats
    print(f"\n📈 Summary:")
    print(f"    Total ads: {len(ads)}")
    print(f"    Active: {sum(1 for a in ads if a.is_active)}")
    
    # Count by creative format (with correct DCO handling)
    format_counts = {}
    for ad in ads:
        has_video = len(ad.video_urls) > 0
        has_image = len(ad.image_urls) > 0
        num_cards = len(ad.image_urls) if not has_video else 0
        fmt = derive_creative_format(
            ad.display_format, 
            has_video=has_video, 
            num_cards=num_cards, 
            has_image=has_image
        )
        format_counts[fmt] = format_counts.get(fmt, 0) + 1
    
    print(f"    By format: {format_counts}")
    
    # DCO stats
    dco_count = sum(1 for a in ads if a.is_dco)
    catalog_count = sum(1 for a in ads if a.is_catalog_template)
    print(f"    DCO ads: {dco_count}/{len(ads)}")
    print(f"    Catalog template ads: {catalog_count}/{len(ads)}")
    
    # Count with non-template body
    non_template = sum(1 for a in ads if a.body_text and "{{" not in a.body_text)
    print(f"    Ads with real body text (non-template): {non_template}/{len(ads)}")
    
    # Show "other" ads for debugging
    other_ads = [a for a in ads if derive_creative_format(
        a.display_format, 
        has_video=len(a.video_urls) > 0, 
        num_cards=len(a.image_urls), 
        has_image=len(a.image_urls) > 0
    ) == "other"]
    if other_ads:
        print(f"\n⚠️  Ads classified as 'other': {len(other_ads)}")
        for ad in other_ads[:3]:
            print(f"    - ID: {ad.ad_id}, display_format: {ad.display_format}, images: {len(ad.image_urls)}, videos: {len(ad.video_urls)}")
    else:
        print(f"\n✅ No ads classified as 'other' - all ads have known format!")


if __name__ == "__main__":
    main()

