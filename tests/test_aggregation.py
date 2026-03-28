"""
Phase 5 test suite for brand aggregation.

Tests validate that:
1. Percentages (pct_video, pct_ugc_style, etc.) are computed correctly
2. Dominant hooks and value props are ordered by frequency with correct shares
3. Empty brand handling produces safe defaults (no divide-by-zero)

Following TDD approach as specified in TESTING.md and IMPLEMENTATION_PLAN.md Phase 5.
"""
import json
import sys
import tempfile
from datetime import date
from pathlib import Path

import pytest

# Add src to path for imports
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from lumiad_adintel.models import AdTag, BrandSummary


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict | list:
    """Load a JSON fixture file."""
    with open(FIXTURES_DIR / name) as f:
        return json.load(f)


def create_ad_tag(
    ad_id: str,
    brand_id: str = "test_brand",
    creative_format: str = "video",
    is_ugc_style: bool = False,
    has_human_face: bool = False,
    hook_type: str = "feature_first",
    primary_value_prop: str = "quality",
    **kwargs
) -> AdTag:
    """Create an AdTag with sensible defaults for testing."""
    defaults = {
        "ad_id": ad_id,
        "brand_id": brand_id,
        "creative_format": creative_format,
        "is_ugc_style": is_ugc_style,
        "has_human_face": has_human_face,
        "num_people_visible": 1 if has_human_face else 0,
        "has_on_screen_text": False,
        "hook_type": hook_type,
        "hook_text_excerpt": "Test hook",
        "message_style": "demo",
        "value_props": [primary_value_prop],
        "primary_value_prop": primary_value_prop,
        "emotional_tone": "neutral",
        "product_category": "test product",
        "topic_tags": [],
        "funnel_stage_guess": "unknown",
        "headline_style": "statement",
        "mentions_discount": False,
        "mentions_social_proof": False,
        "mentions_urgency": False,
        "mentions_guarantee": False,
        "schema_version": 1,
    }
    defaults.update(kwargs)
    return AdTag(**defaults)


# Import functions to test (will be implemented in summarize_brands.py)
# These imports will fail initially (TDD approach) until we implement the functions
try:
    from lumiad_adintel.summarize_brands import (
        aggregate_brand_summary,
        compute_format_percentages,
        compute_dominant_hooks,
        compute_dominant_value_props,
        load_tagged_ads_for_brand,
        save_brand_summaries,
    )
    SUMMARIZE_IMPLEMENTED = True
except ImportError:
    SUMMARIZE_IMPLEMENTED = False


@pytest.mark.skipif(not SUMMARIZE_IMPLEMENTED, reason="summarize_brands not yet implemented")
class TestComputeFormatPercentages:
    """Test format percentage calculations."""

    def test_pct_video_and_ugc_basic(self):
        """
        Test: 4 ads, 3 video, 1 image, 2 UGC → verify percentages.
        
        From IMPLEMENTATION_PLAN.md Phase 5 Test 1.
        """
        ads = [
            create_ad_tag("ad1", creative_format="video", is_ugc_style=True),
            create_ad_tag("ad2", creative_format="video", is_ugc_style=True),
            create_ad_tag("ad3", creative_format="video", is_ugc_style=False),
            create_ad_tag("ad4", creative_format="image", is_ugc_style=False),
        ]
        
        result = compute_format_percentages(ads)
        
        # 3/4 = 0.75 video
        assert result["pct_video"] == 0.75
        # 1/4 = 0.25 static (image + carousel count as static)
        assert result["pct_static"] == 0.25
        # 2/4 = 0.5 UGC
        assert result["pct_ugc_style"] == 0.5

    def test_pct_with_human_on_screen(self):
        """Test percentage of ads with human faces."""
        ads = [
            create_ad_tag("ad1", has_human_face=True),
            create_ad_tag("ad2", has_human_face=True),
            create_ad_tag("ad3", has_human_face=False),
            create_ad_tag("ad4", has_human_face=True),
            create_ad_tag("ad5", has_human_face=False),
        ]
        
        result = compute_format_percentages(ads)
        
        # 3/5 = 0.6
        assert result["pct_with_human_on_screen"] == 0.6

    def test_all_video_ads(self):
        """Test when all ads are video."""
        ads = [
            create_ad_tag("ad1", creative_format="video"),
            create_ad_tag("ad2", creative_format="video"),
        ]
        
        result = compute_format_percentages(ads)
        
        assert result["pct_video"] == 1.0
        assert result["pct_static"] == 0.0

    def test_mixed_formats_with_carousel(self):
        """Test carousel ads count as static."""
        ads = [
            create_ad_tag("ad1", creative_format="video"),
            create_ad_tag("ad2", creative_format="image"),
            create_ad_tag("ad3", creative_format="carousel"),
            create_ad_tag("ad4", creative_format="other"),
        ]
        
        result = compute_format_percentages(ads)
        
        # 1/4 = 0.25 video
        assert result["pct_video"] == 0.25
        # image + carousel = 2/4 = 0.5 static
        assert result["pct_static"] == 0.5


@pytest.mark.skipif(not SUMMARIZE_IMPLEMENTED, reason="summarize_brands not yet implemented")
class TestComputeDominantHooks:
    """Test dominant hook type calculations."""

    def test_dominant_hooks_ordering(self):
        """
        Test: 5 ads with 3 discount_first, 2 feature_first → check ordering and shares.
        
        From IMPLEMENTATION_PLAN.md Phase 5 Test 2.
        """
        ads = [
            create_ad_tag("ad1", hook_type="discount_first"),
            create_ad_tag("ad2", hook_type="discount_first"),
            create_ad_tag("ad3", hook_type="discount_first"),
            create_ad_tag("ad4", hook_type="feature_first"),
            create_ad_tag("ad5", hook_type="feature_first"),
        ]
        
        result = compute_dominant_hooks(ads)
        
        # Should be ordered by frequency (descending)
        assert len(result) >= 2
        assert result[0]["hook_type"] == "discount_first"
        assert result[0]["share"] == 0.6  # 3/5
        assert result[1]["hook_type"] == "feature_first"
        assert result[1]["share"] == 0.4  # 2/5

    def test_dominant_hooks_single_type(self):
        """Test when all ads have the same hook type."""
        ads = [
            create_ad_tag("ad1", hook_type="social_proof"),
            create_ad_tag("ad2", hook_type="social_proof"),
            create_ad_tag("ad3", hook_type="social_proof"),
        ]
        
        result = compute_dominant_hooks(ads)
        
        assert len(result) == 1
        assert result[0]["hook_type"] == "social_proof"
        assert result[0]["share"] == 1.0

    def test_dominant_hooks_many_types(self):
        """Test with many different hook types."""
        ads = [
            create_ad_tag("ad1", hook_type="discount_first"),
            create_ad_tag("ad2", hook_type="discount_first"),
            create_ad_tag("ad3", hook_type="social_proof"),
            create_ad_tag("ad4", hook_type="feature_first"),
            create_ad_tag("ad5", hook_type="urgency_fomo"),
            create_ad_tag("ad6", hook_type="problem_agitate_solution"),
        ]
        
        result = compute_dominant_hooks(ads)
        
        # First should be discount_first with 2/6 = 0.333...
        assert result[0]["hook_type"] == "discount_first"
        assert abs(result[0]["share"] - 2/6) < 0.01
        # All other types have 1/6 share
        for item in result[1:]:
            assert abs(item["share"] - 1/6) < 0.01


@pytest.mark.skipif(not SUMMARIZE_IMPLEMENTED, reason="summarize_brands not yet implemented")
class TestComputeDominantValueProps:
    """Test dominant value prop calculations."""

    def test_dominant_value_props_ordering(self):
        """Test value props are ordered by frequency."""
        ads = [
            create_ad_tag("ad1", primary_value_prop="price"),
            create_ad_tag("ad2", primary_value_prop="price"),
            create_ad_tag("ad3", primary_value_prop="price"),
            create_ad_tag("ad4", primary_value_prop="convenience"),
            create_ad_tag("ad5", primary_value_prop="quality"),
        ]
        
        result = compute_dominant_value_props(ads)
        
        assert result[0]["value_prop"] == "price"
        assert result[0]["share"] == 0.6  # 3/5
        assert result[1]["value_prop"] == "convenience"
        assert result[1]["share"] == 0.2  # 1/5

    def test_dominant_value_props_skips_unknown(self):
        """Test that 'unknown' value props are excluded or handled properly."""
        ads = [
            create_ad_tag("ad1", primary_value_prop="price"),
            create_ad_tag("ad2", primary_value_prop="unknown"),
            create_ad_tag("ad3", primary_value_prop="price"),
        ]
        
        result = compute_dominant_value_props(ads)
        
        # Price should dominate, unknown may be excluded or shown
        assert result[0]["value_prop"] == "price"
        # Share depends on whether unknown is counted
        assert result[0]["share"] >= 0.5


@pytest.mark.skipif(not SUMMARIZE_IMPLEMENTED, reason="summarize_brands not yet implemented")
class TestEmptyBrandHandling:
    """Test handling of brands with no ads."""

    def test_empty_brand_handling(self):
        """
        Test: No ads → summary with num_ads_sampled=0, safe default percentages (0.0).
        
        From IMPLEMENTATION_PLAN.md Phase 5 Test 3.
        """
        ads = []
        
        summary = aggregate_brand_summary(
            brand_id="empty_brand",
            brand_name="Empty Brand",
            ad_tags=ads,
            period_start="2025-01-01",
            period_end="2025-03-01",
        )
        
        assert summary.num_ads_sampled == 0
        assert summary.num_active_ads == 0
        assert summary.pct_video == 0.0
        assert summary.pct_static == 0.0
        assert summary.pct_ugc_style == 0.0
        assert summary.pct_with_human_on_screen == 0.0
        assert summary.dominant_hook_types == []
        assert summary.dominant_value_props == []

    def test_format_percentages_empty_list(self):
        """Test that empty list returns zero percentages."""
        result = compute_format_percentages([])
        
        assert result["pct_video"] == 0.0
        assert result["pct_static"] == 0.0
        assert result["pct_ugc_style"] == 0.0
        assert result["pct_with_human_on_screen"] == 0.0

    def test_dominant_hooks_empty_list(self):
        """Test that empty list returns empty hooks."""
        result = compute_dominant_hooks([])
        assert result == []

    def test_dominant_value_props_empty_list(self):
        """Test that empty list returns empty value props."""
        result = compute_dominant_value_props([])
        assert result == []


@pytest.mark.skipif(not SUMMARIZE_IMPLEMENTED, reason="summarize_brands not yet implemented")
class TestAggregateBrandSummary:
    """Test the full aggregation function."""

    def test_aggregate_brand_summary_basic(self):
        """Test basic aggregation with sample ads."""
        ads = [
            create_ad_tag("ad1", creative_format="video", is_ugc_style=True, 
                         hook_type="discount_first", primary_value_prop="price",
                         has_human_face=True),
            create_ad_tag("ad2", creative_format="video", is_ugc_style=False,
                         hook_type="discount_first", primary_value_prop="price",
                         has_human_face=True),
            create_ad_tag("ad3", creative_format="image", is_ugc_style=False,
                         hook_type="feature_first", primary_value_prop="quality",
                         has_human_face=False),
        ]
        
        summary = aggregate_brand_summary(
            brand_id="test_brand",
            brand_name="Test Brand",
            ad_tags=ads,
            period_start="2025-01-01",
            period_end="2025-03-01",
        )
        
        assert isinstance(summary, BrandSummary)
        assert summary.brand_id == "test_brand"
        assert summary.brand_name == "Test Brand"
        assert summary.num_ads_sampled == 3
        assert summary.pct_video == pytest.approx(2/3, rel=0.01)
        assert summary.pct_ugc_style == pytest.approx(1/3, rel=0.01)
        assert summary.pct_with_human_on_screen == pytest.approx(2/3, rel=0.01)
        
        # Check dominant hooks
        assert len(summary.dominant_hook_types) >= 1
        assert summary.dominant_hook_types[0]["hook_type"] == "discount_first"
        assert summary.dominant_hook_types[0]["share"] == pytest.approx(2/3, rel=0.01)
        
        # Check dominant value props
        assert len(summary.dominant_value_props) >= 1
        assert summary.dominant_value_props[0]["value_prop"] == "price"

    def test_aggregate_brand_summary_from_fixture(self):
        """Test aggregation using fixture data."""
        fixture_data = load_fixture("adtag_samples_for_aggregation.json")
        ads = [AdTag(**ad_data) for ad_data in fixture_data]
        
        summary = aggregate_brand_summary(
            brand_id="bowflex",
            brand_name="Bowflex",
            ad_tags=ads,
            period_start="2025-08-01",
            period_end="2025-11-01",
        )
        
        assert summary.brand_id == "bowflex"
        assert summary.num_ads_sampled == 3
        # 2 videos out of 3
        assert summary.pct_video == pytest.approx(2/3, rel=0.01)
        # 1 UGC out of 3
        assert summary.pct_ugc_style == pytest.approx(1/3, rel=0.01)
        # 2 with human face out of 3
        assert summary.pct_with_human_on_screen == pytest.approx(2/3, rel=0.01)


@pytest.mark.skipif(not SUMMARIZE_IMPLEMENTED, reason="summarize_brands not yet implemented")
class TestLoadAndSave:
    """Test loading tagged ads and saving summaries."""

    def test_load_tagged_ads_for_brand(self):
        """Test loading tagged ads from file."""
        tagged_dir = Path(__file__).parent.parent / "data" / "tagged"
        
        # Only run if we have tagged data
        if not (tagged_dir / "bowflex.json").exists():
            pytest.skip("No tagged data available")
        
        ads = load_tagged_ads_for_brand(tagged_dir, "bowflex")
        
        assert len(ads) > 0
        assert all(isinstance(ad, AdTag) for ad in ads)
        assert all(ad.brand_id == "bowflex" for ad in ads)

    def test_save_brand_summaries(self):
        """Test saving brand summaries to JSON."""
        summaries = {
            "brand1": BrandSummary(
                brand_id="brand1",
                brand_name="Brand One",
                period_start="2025-01-01",
                period_end="2025-03-01",
                num_ads_sampled=10,
                num_active_ads=5,
                pct_video=0.7,
                pct_static=0.3,
                pct_ugc_style=0.4,
                pct_with_human_on_screen=0.5,
                dominant_hook_types=[{"hook_type": "discount_first", "share": 0.5}],
                dominant_value_props=[{"value_prop": "price", "share": 0.6}],
            ),
            "brand2": BrandSummary(
                brand_id="brand2",
                brand_name="Brand Two",
                period_start="2025-01-01",
                period_end="2025-03-01",
                num_ads_sampled=5,
                num_active_ads=3,
                pct_video=0.6,
                pct_static=0.4,
            ),
        }
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "summaries.json"
            save_brand_summaries(summaries, output_path)
            
            assert output_path.exists()
            
            with open(output_path) as f:
                saved_data = json.load(f)
            
            assert "brand1" in saved_data
            assert "brand2" in saved_data
            assert saved_data["brand1"]["brand_name"] == "Brand One"
            assert saved_data["brand1"]["pct_video"] == 0.7

