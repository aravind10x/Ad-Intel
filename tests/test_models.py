"""
Test suite for Pydantic data models.

Following TDD approach - tests are written first, then models are implemented to satisfy them.
"""
import sys
from pathlib import Path
from datetime import datetime

import pytest
from pydantic import ValidationError

# Add src to path for imports
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from lumiad_adintel.models import AdRaw, AdTag, BrandSummary


class TestAdRaw:
    """Test AdRaw model validation and instantiation."""

    def test_adraw_minimal_valid(self):
        """Test that a minimal valid AdRaw instance can be created."""
        data = {
            "ad_id": "1045733057481599",
            "brand_id": "cultfit",
            "page_id": "80379486838",
            "page_name": "SNIPES USA",
            "start_date": "2025-05-20T07:00:00Z",
            "is_active": True,
            "publisher_platforms": ["FACEBOOK", "INSTAGRAM"],
            "display_format": "VIDEO",
            "body_text": "Check out our amazing product!",
            "cta_type": "SHOP_NOW",
        }
        ad = AdRaw(**data)
        assert ad.ad_id == "1045733057481599"
        assert ad.brand_id == "cultfit"
        assert ad.page_id == "80379486838"
        assert ad.body_text == "Check out our amazing product!"
        assert ad.is_active is True

    def test_adraw_with_all_fields(self):
        """Test AdRaw with all optional fields populated."""
        data = {
            "ad_id": "1045733057481599",
            "brand_id": "cultfit",
            "page_id": "80379486838",
            "page_name": "Brand Name",
            "start_date": "2025-05-20T07:00:00Z",
            "end_date": "2025-05-22T07:00:00Z",
            "is_active": False,
            "publisher_platforms": ["FACEBOOK", "INSTAGRAM"],
            "display_format": "SINGLE_IMAGE",
            "body_text": "Primary ad text here",
            "headline": "Buy Now!",
            "cta_type": "SHOP_NOW",
            "cta_text": "Shop Now",
            "link_url": "https://brand.com/product/123",
            "image_urls": ["https://cdn.example.com/image1.jpg"],
            "video_urls": [],
        }
        ad = AdRaw(**data)
        assert ad.ad_id == "1045733057481599"
        assert ad.headline == "Buy Now!"
        assert ad.link_url == "https://brand.com/product/123"
        assert len(ad.image_urls) == 1
        assert ad.end_date == "2025-05-22T07:00:00Z"

    def test_adraw_defaults(self):
        """Test that optional fields have sensible defaults."""
        data = {
            "ad_id": "123",
            "brand_id": "test",
            "page_id": "456",
            "page_name": "Test",
            "start_date": "2025-01-01T00:00:00Z",
            "is_active": True,
            "publisher_platforms": ["FACEBOOK"],
            "display_format": "VIDEO",
            "body_text": "Text",
            "cta_type": "LEARN_MORE",
        }
        ad = AdRaw(**data)
        assert ad.headline is None
        assert ad.end_date is None
        assert ad.cta_text is None
        assert ad.link_url is None
        assert ad.image_urls == []
        assert ad.video_urls == []


class TestAdTag:
    """Test AdTag model validation and enum handling."""

    def test_adtag_minimal_valid(self):
        """Test that a minimal valid AdTag instance can be created."""
        data = {
            "ad_id": "1045733057481599",
            "brand_id": "cultfit",
            "creative_format": "video",
            "hook_type": "discount_first",
            "message_style": "offer_led",
            "emotional_tone": "excitement",
            "headline_style": "statement",
            "schema_version": 1,
        }
        tag = AdTag(**data)
        assert tag.ad_id == "1045733057481599"
        assert tag.brand_id == "cultfit"
        assert tag.creative_format == "video"
        assert tag.hook_type == "discount_first"
        assert tag.schema_version == 1

    def test_adtag_with_all_fields(self):
        """Test AdTag with all fields populated."""
        data = {
            "ad_id": "1045733057481599",
            "brand_id": "cultfit",
            "creative_format": "video",
            "is_ugc_style": True,
            "has_human_face": True,
            "num_people_visible": 2,
            "has_on_screen_text": True,
            "hook_type": "problem_agitate_solution",
            "hook_text_excerpt": "Tired of back pain?",
            "message_style": "testimonial",
            "value_props": ["price", "quality", "convenience"],
            "primary_value_prop": "quality",
            "emotional_tone": "relief",
            "product_category": "massage chair",
            "topic_tags": ["back pain", "home wellness"],
            "funnel_stage_guess": "prospecting",
            "headline_style": "question",
            "mentions_discount": True,
            "mentions_social_proof": True,
            "mentions_urgency": False,
            "mentions_guarantee": True,
            "schema_version": 1,
        }
        tag = AdTag(**data)
        assert tag.is_ugc_style is True
        assert tag.num_people_visible == 2
        assert tag.hook_type == "problem_agitate_solution"
        assert tag.primary_value_prop == "quality"
        assert len(tag.value_props) == 3
        assert len(tag.topic_tags) == 2
        assert tag.mentions_social_proof is True

    def test_adtag_valid_hook_types(self):
        """Test that all valid hook_type enum values are accepted."""
        valid_hook_types = [
            "discount_first",
            "social_proof",
            "problem_agitate_solution",
            "before_after",
            "feature_first",
            "comparison",
            "urgency_fomo",
            "other",
        ]
        base_data = {
            "ad_id": "123",
            "brand_id": "test",
            "creative_format": "image",
            "message_style": "demo",
            "emotional_tone": "neutral",
            "headline_style": "statement",
            "schema_version": 1,
        }
        for hook_type in valid_hook_types:
            data = {**base_data, "hook_type": hook_type}
            tag = AdTag(**data)
            assert tag.hook_type == hook_type

    def test_adtag_valid_message_styles(self):
        """Test that all valid message_style enum values are accepted."""
        valid_message_styles = [
            "testimonial",
            "demo",
            "how_to",
            "narrative",
            "offer_led",
            "other",
        ]
        base_data = {
            "ad_id": "123",
            "brand_id": "test",
            "creative_format": "image",
            "hook_type": "feature_first",
            "emotional_tone": "neutral",
            "headline_style": "statement",
            "schema_version": 1,
        }
        for message_style in valid_message_styles:
            data = {**base_data, "message_style": message_style}
            tag = AdTag(**data)
            assert tag.message_style == message_style

    def test_adtag_valid_emotional_tones(self):
        """Test that all valid emotional_tone enum values are accepted."""
        valid_emotional_tones = [
            "excitement",
            "relief",
            "aspiration",
            "trust",
            "fomo",
            "curiosity",
            "neutral",
            "other",
        ]
        base_data = {
            "ad_id": "123",
            "brand_id": "test",
            "creative_format": "image",
            "hook_type": "feature_first",
            "message_style": "demo",
            "headline_style": "statement",
            "schema_version": 1,
        }
        for emotional_tone in valid_emotional_tones:
            data = {**base_data, "emotional_tone": emotional_tone}
            tag = AdTag(**data)
            assert tag.emotional_tone == emotional_tone

    def test_adtag_valid_creative_formats(self):
        """Test that all valid creative_format values are accepted."""
        valid_formats = ["video", "image", "carousel", "other"]
        base_data = {
            "ad_id": "123",
            "brand_id": "test",
            "hook_type": "feature_first",
            "message_style": "demo",
            "emotional_tone": "neutral",
            "headline_style": "statement",
            "schema_version": 1,
        }
        for creative_format in valid_formats:
            data = {**base_data, "creative_format": creative_format}
            tag = AdTag(**data)
            assert tag.creative_format == creative_format

    def test_adtag_valid_funnel_stages(self):
        """Test that all valid funnel_stage_guess values are accepted."""
        valid_funnel_stages = ["prospecting", "retargeting", "unknown"]
        base_data = {
            "ad_id": "123",
            "brand_id": "test",
            "creative_format": "image",
            "hook_type": "feature_first",
            "message_style": "demo",
            "emotional_tone": "neutral",
            "headline_style": "statement",
            "schema_version": 1,
        }
        for funnel_stage in valid_funnel_stages:
            data = {**base_data, "funnel_stage_guess": funnel_stage}
            tag = AdTag(**data)
            assert tag.funnel_stage_guess == funnel_stage

    def test_adtag_valid_headline_styles(self):
        """Test that all valid headline_style values are accepted."""
        valid_headline_styles = ["question", "statement", "listicle", "unknown"]
        base_data = {
            "ad_id": "123",
            "brand_id": "test",
            "creative_format": "image",
            "hook_type": "feature_first",
            "message_style": "demo",
            "emotional_tone": "neutral",
            "schema_version": 1,
        }
        for headline_style in valid_headline_styles:
            data = {**base_data, "headline_style": headline_style}
            tag = AdTag(**data)
            assert tag.headline_style == headline_style

    def test_adtag_invalid_hook_type_fails(self):
        """Test that an invalid hook_type raises ValidationError."""
        data = {
            "ad_id": "123",
            "brand_id": "test",
            "creative_format": "image",
            "hook_type": "invalid_hook_type",
            "message_style": "demo",
            "emotional_tone": "neutral",
            "headline_style": "statement",
            "schema_version": 1,
        }
        with pytest.raises(ValidationError) as exc_info:
            AdTag(**data)
        assert "hook_type" in str(exc_info.value)

    def test_adtag_invalid_emotional_tone_fails(self):
        """Test that an invalid emotional_tone raises ValidationError."""
        data = {
            "ad_id": "123",
            "brand_id": "test",
            "creative_format": "image",
            "hook_type": "feature_first",
            "message_style": "demo",
            "emotional_tone": "crazy_emotion",
            "headline_style": "statement",
            "schema_version": 1,
        }
        with pytest.raises(ValidationError) as exc_info:
            AdTag(**data)
        assert "emotional_tone" in str(exc_info.value)

    def test_adtag_defaults(self):
        """Test that optional fields have sensible defaults."""
        data = {
            "ad_id": "123",
            "brand_id": "test",
            "creative_format": "image",
            "hook_type": "feature_first",
            "message_style": "demo",
            "emotional_tone": "neutral",
            "headline_style": "statement",
            "schema_version": 1,
        }
        tag = AdTag(**data)
        assert tag.is_ugc_style is False
        assert tag.has_human_face is False
        assert tag.num_people_visible == 0
        assert tag.has_on_screen_text is False
        assert tag.hook_text_excerpt is None
        assert tag.value_props == []
        assert tag.primary_value_prop == "unknown"
        assert tag.product_category == "unknown"
        assert tag.topic_tags == []
        assert tag.funnel_stage_guess == "unknown"
        assert tag.mentions_discount is False
        assert tag.mentions_social_proof is False
        assert tag.mentions_urgency is False
        assert tag.mentions_guarantee is False

    def test_adtag_boolean_fields_are_boolean(self):
        """Test that boolean fields are actual booleans, not strings."""
        data = {
            "ad_id": "123",
            "brand_id": "test",
            "creative_format": "video",
            "is_ugc_style": True,
            "has_human_face": False,
            "has_on_screen_text": True,
            "hook_type": "discount_first",
            "message_style": "offer_led",
            "emotional_tone": "excitement",
            "headline_style": "statement",
            "mentions_discount": True,
            "mentions_social_proof": False,
            "mentions_urgency": True,
            "mentions_guarantee": False,
            "schema_version": 1,
        }
        tag = AdTag(**data)
        assert isinstance(tag.is_ugc_style, bool)
        assert isinstance(tag.has_human_face, bool)
        assert isinstance(tag.has_on_screen_text, bool)
        assert isinstance(tag.mentions_discount, bool)
        assert isinstance(tag.mentions_social_proof, bool)
        assert isinstance(tag.mentions_urgency, bool)
        assert isinstance(tag.mentions_guarantee, bool)


class TestBrandSummary:
    """Test BrandSummary model validation and aggregation fields."""

    def test_brandsummary_minimal_valid(self):
        """Test that a minimal valid BrandSummary instance can be created."""
        data = {
            "brand_id": "cultfit",
            "brand_name": "Cult.Fit",
            "period_start": "2025-08-01",
            "period_end": "2025-10-30",
            "num_ads_sampled": 35,
            "num_active_ads": 12,
        }
        summary = BrandSummary(**data)
        assert summary.brand_id == "cultfit"
        assert summary.brand_name == "Cult.Fit"
        assert summary.num_ads_sampled == 35
        assert summary.num_active_ads == 12

    def test_brandsummary_with_all_fields(self):
        """Test BrandSummary with all fields populated."""
        data = {
            "brand_id": "cultfit",
            "brand_name": "Cult.Fit",
            "period_start": "2025-08-01",
            "period_end": "2025-10-30",
            "num_ads_sampled": 35,
            "num_active_ads": 12,
            "pct_video": 0.8,
            "pct_static": 0.2,
            "pct_ugc_style": 0.25,
            "pct_with_human_on_screen": 0.3,
            "dominant_hook_types": [
                {"hook_type": "discount_first", "share": 0.25},
                {"hook_type": "problem_first", "share": 0.6},
            ],
            "dominant_value_props": [
                {"value_prop": "price", "share": 0.5},
                {"value_prop": "quality", "share": 0.2},
            ],
            "approx_sku_count_on_site": 50,
            "approx_sku_with_any_ad": 10,
            "approx_catalog_coverage_pct": 0.2,
            "creative_refresh_rate_per_month": 10.5,
            "num_ads_older_than_60d_still_active": 5,
        }
        summary = BrandSummary(**data)
        assert summary.pct_video == 0.8
        assert summary.pct_ugc_style == 0.25
        assert len(summary.dominant_hook_types) == 2
        assert len(summary.dominant_value_props) == 2
        assert summary.approx_catalog_coverage_pct == 0.2
        assert summary.creative_refresh_rate_per_month == 10.5

    def test_brandsummary_accepts_int_and_float(self):
        """Test that numeric fields accept both int and float types."""
        data = {
            "brand_id": "test",
            "brand_name": "Test",
            "period_start": "2025-01-01",
            "period_end": "2025-03-31",
            "num_ads_sampled": 10,  # int
            "num_active_ads": 5,  # int
            "pct_video": 0.6,  # float
            "pct_static": 0.4,  # float
            "creative_refresh_rate_per_month": 8,  # int
        }
        summary = BrandSummary(**data)
        assert summary.num_ads_sampled == 10
        assert summary.pct_video == 0.6
        assert summary.creative_refresh_rate_per_month == 8

    def test_brandsummary_defaults(self):
        """Test that optional fields have sensible defaults."""
        data = {
            "brand_id": "test",
            "brand_name": "Test",
            "period_start": "2025-01-01",
            "period_end": "2025-03-31",
            "num_ads_sampled": 0,
            "num_active_ads": 0,
        }
        summary = BrandSummary(**data)
        assert summary.pct_video is None
        assert summary.pct_static is None
        assert summary.pct_ugc_style is None
        assert summary.pct_with_human_on_screen is None
        assert summary.dominant_hook_types == []
        assert summary.dominant_value_props == []
        assert summary.approx_sku_count_on_site is None
        assert summary.approx_sku_with_any_ad is None
        assert summary.approx_catalog_coverage_pct is None
        assert summary.creative_refresh_rate_per_month is None
        assert summary.num_ads_older_than_60d_still_active is None

    def test_brandsummary_empty_ads_scenario(self):
        """Test BrandSummary when no ads were sampled."""
        data = {
            "brand_id": "empty_brand",
            "brand_name": "Empty Brand",
            "period_start": "2025-01-01",
            "period_end": "2025-03-31",
            "num_ads_sampled": 0,
            "num_active_ads": 0,
            "pct_video": 0.0,
            "pct_static": 0.0,
            "pct_ugc_style": 0.0,
        }
        summary = BrandSummary(**data)
        assert summary.num_ads_sampled == 0
        assert summary.pct_video == 0.0
        assert summary.dominant_hook_types == []

