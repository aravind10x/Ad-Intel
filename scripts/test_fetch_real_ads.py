#!/usr/bin/env python
"""
Manual test script to fetch real ads from SearchAPI.

Usage:
    cd /Users/aravind/KruxAI/ad_intel
    conda activate lumiad-adintel
    python scripts/test_fetch_real_ads.py
"""
import sys
import json
from pathlib import Path
from datetime import date, timedelta
from dotenv import load_dotenv

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from lumiad_adintel.searchapi_client import fetch_meta_ads, normalize_ads

# Load environment variables from .env
load_dotenv()


def main():
    # Test brands from sample CSV
    test_brands = [
        {"brand_id": "bowflex", "page_id": "147194858937", "name": "Bowflex"},
        {"brand_id": "concept2", "page_id": "24167296710", "name": "Concept2"},
    ]
    
    # Date range: last 90 days
    end_date = date.today()
    start_date = end_date - timedelta(days=90)
    
    print(f"Fetching ads from {start_date} to {end_date}")
    print("=" * 60)
    
    for brand in test_brands[:1]:  # Just test first brand to save API credits
        print(f"\n📦 Testing brand: {brand['name']} (page_id: {brand['page_id']})")
        print("-" * 40)
        
        try:
            # Fetch raw response
            response = fetch_meta_ads(
                page_id=brand["page_id"],
                country="US",
                start_date=start_date,
                end_date=end_date,
            )
            
            # Save raw response for debugging
            output_dir = Path(__file__).parent.parent / "data" / "raw"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            raw_file = output_dir / f"{brand['brand_id']}_raw.json"
            with open(raw_file, "w") as f:
                json.dump(response, f, indent=2)
            print(f"✅ Saved raw response to: {raw_file}")
            
            # Normalize ads
            ads = normalize_ads(response, brand_id=brand["brand_id"])
            print(f"✅ Normalized {len(ads)} ads")
            
            # Print summary of first few ads
            print(f"\n📊 Sample ads (first 3):")
            for i, ad in enumerate(ads[:3]):
                print(f"\n  Ad {i+1}:")
                print(f"    ID: {ad.ad_id}")
                print(f"    Format: {ad.display_format}")
                print(f"    Active: {ad.is_active}")
                print(f"    CTA: {ad.cta_type}")
                print(f"    Body (first 100 chars): {ad.body_text[:100]}...")
                print(f"    Headline: {ad.headline}")
                print(f"    Link: {ad.link_url}")
                print(f"    Images: {len(ad.image_urls)}, Videos: {len(ad.video_urls)}")
            
            # Summary stats
            print(f"\n📈 Summary:")
            print(f"    Total ads: {len(ads)}")
            print(f"    Active: {sum(1 for a in ads if a.is_active)}")
            print(f"    Video: {sum(1 for a in ads if 'VIDEO' in a.display_format.upper())}")
            print(f"    Image: {sum(1 for a in ads if 'IMAGE' in a.display_format.upper())}")
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()

