"""
Test suite for SearchAPI client and ad normalization.

Following TDD approach - tests are written first, then implementation.
"""
import json
import sys
from pathlib import Path
from datetime import date
from unittest.mock import patch, MagicMock

import pytest

# Add src to path for imports
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from lumiad_adintel.searchapi_client import (
    normalize_ads,
    normalize_single_ad,
    derive_creative_format,
    fetch_meta_ads,
    _is_catalog_template,
)
from lumiad_adintel.models import AdRaw


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict:
    """Load a JSON fixture file."""
    with open(FIXTURES_DIR / name) as f:
        return json.load(f)


class TestDeriveCreativeFormat:
    """Test creative_format derivation logic."""

    def test_video_format_from_display_format(self):
        """VIDEO display_format should map to 'video'."""
        assert derive_creative_format("VIDEO", has_video=True) == "video"
        assert derive_creative_format("VIDEO", has_video=False) == "video"

    def test_single_image_format(self):
        """SINGLE_IMAGE display_format should map to 'image'."""
        assert derive_creative_format("SINGLE_IMAGE", has_video=False, has_image=True) == "image"

    def test_multi_images_format(self):
        """MULTI_IMAGES display_format should map to 'carousel'."""
        assert derive_creative_format("MULTI_IMAGES", has_video=False) == "carousel"

    def test_carousel_from_display_format(self):
        """CAROUSEL display_format should map to 'carousel'."""
        assert derive_creative_format("CAROUSEL", has_video=False) == "carousel"

    def test_video_presence_overrides_image(self):
        """If video is present, format should be 'video' even if display says IMAGE."""
        assert derive_creative_format("SINGLE_IMAGE", has_video=True) == "video"

    def test_unknown_format_maps_to_other(self):
        """Unknown display_format should map to 'other'."""
        assert derive_creative_format("UNKNOWN_FORMAT", has_video=False) == "other"
        assert derive_creative_format("SLIDESHOW", has_video=False) == "other"

    def test_non_dco_multiple_cards_is_carousel(self):
        """For non-DCO ads, multiple cards = carousel."""
        # MULTI_IMAGES with multiple cards is carousel
        assert derive_creative_format("MULTI_IMAGES", has_video=False, num_cards=3, has_image=True) == "carousel"
        # Even without explicit display format, multiple cards = carousel for non-DCO
        assert derive_creative_format("", has_video=False, num_cards=3, has_image=True) == "carousel"

    def test_dco_with_video_is_video(self):
        """DCO ad with video should be 'video'."""
        assert derive_creative_format("DCO", has_video=True, num_cards=4, has_image=True) == "video"

    def test_dco_without_video_is_image_not_carousel(self):
        """DCO ad without video should be 'image' even with multiple cards (cards are variants)."""
        # DCO with 4 cards but no video - should be IMAGE, not carousel
        # Because DCO cards are optimization variants, not carousel slides
        assert derive_creative_format("DCO", has_video=False, num_cards=4, has_image=True) == "image"
        assert derive_creative_format("DCO", has_video=False, num_cards=1, has_image=True) == "image"

    def test_dco_without_any_media_is_other(self):
        """DCO ad without video or image should be 'other'."""
        assert derive_creative_format("DCO", has_video=False, num_cards=4, has_image=False) == "other"


class TestNormalizeSingleAd:
    """Test single ad normalization from SearchAPI format."""

    def test_normalize_video_ad(self):
        """Test normalizing a video ad with all fields."""
        fixture = load_fixture("searchapi_sample_response.json")
        ad_data = fixture["ads"][0]  # Video ad
        
        ad_raw = normalize_single_ad(ad_data, brand_id="bowflex")
        
        assert ad_raw.ad_id == "1045733057481599"
        assert ad_raw.brand_id == "bowflex"
        assert ad_raw.page_id == "147194858937"
        assert ad_raw.page_name == "Bowflex"
        assert ad_raw.start_date == "2025-05-20T07:00:00Z"
        assert ad_raw.end_date == "2025-05-22T07:00:00Z"
        assert ad_raw.is_active is False
        assert "FACEBOOK" in ad_raw.publisher_platforms
        assert "INSTAGRAM" in ad_raw.publisher_platforms
        assert ad_raw.display_format == "VIDEO"
        assert "Transform your home" in ad_raw.body_text
        assert ad_raw.headline == "Get Fit at Home"
        assert ad_raw.cta_type == "SHOP_NOW"
        assert ad_raw.cta_text == "Shop Now"
        assert ad_raw.link_url == "https://www.bowflex.com/max-trainer"
        assert len(ad_raw.video_urls) >= 1

    def test_normalize_image_ad(self):
        """Test normalizing a single image ad."""
        fixture = load_fixture("searchapi_sample_response.json")
        ad_data = fixture["ads"][1]  # Image ad
        
        ad_raw = normalize_single_ad(ad_data, brand_id="bowflex")
        
        assert ad_raw.ad_id == "2098765432109876"
        assert ad_raw.display_format == "SINGLE_IMAGE"
        assert ad_raw.is_active is True
        assert ad_raw.end_date is None
        assert "5000+ 5-star reviews" in ad_raw.body_text
        assert ad_raw.headline == "SelectTech Dumbbells"
        assert ad_raw.cta_type == "LEARN_MORE"
        assert len(ad_raw.image_urls) >= 1
        assert len(ad_raw.video_urls) == 0

    def test_normalize_carousel_ad(self):
        """Test normalizing a multi-image carousel ad."""
        fixture = load_fixture("searchapi_sample_response.json")
        ad_data = fixture["ads"][2]  # Carousel ad
        
        ad_raw = normalize_single_ad(ad_data, brand_id="bowflex")
        
        assert ad_raw.ad_id == "3456789012345678"
        assert ad_raw.display_format == "MULTI_IMAGES"
        assert len(ad_raw.publisher_platforms) == 3
        assert "Before: Struggling" in ad_raw.body_text
        assert len(ad_raw.image_urls) >= 2

    def test_normalize_minimal_ad(self):
        """Test normalizing an ad with minimal/missing optional fields."""
        fixture = load_fixture("searchapi_minimal_response.json")
        ad_data = fixture["ads"][0]
        
        ad_raw = normalize_single_ad(ad_data, brand_id="concept2")
        
        assert ad_raw.ad_id == "9876543210123456"
        assert ad_raw.brand_id == "concept2"
        assert ad_raw.page_name == "Concept2"
        assert ad_raw.is_active is True
        assert ad_raw.end_date is None  # Not present in response
        assert ad_raw.headline is None  # Not present in response
        assert ad_raw.cta_text is None  # Not present in response
        assert ad_raw.link_url is None  # Not present in response
        assert "gold standard" in ad_raw.body_text


class TestNormalizeAds:
    """Test batch ad normalization."""

    def test_normalize_ads_basic_mapping(self):
        """Test that normalize_ads correctly maps all ads in response."""
        fixture = load_fixture("searchapi_sample_response.json")
        
        ads = normalize_ads(fixture, brand_id="bowflex")
        
        assert len(ads) == 3
        assert all(isinstance(ad, AdRaw) for ad in ads)
        
        # Check ad_ids match ad_archive_ids
        assert ads[0].ad_id == "1045733057481599"
        assert ads[1].ad_id == "2098765432109876"
        assert ads[2].ad_id == "3456789012345678"
        
        # Check brand_id is set on all
        assert all(ad.brand_id == "bowflex" for ad in ads)

    def test_normalize_ads_empty_response(self):
        """Test that empty ads list returns empty list."""
        fixture = load_fixture("searchapi_empty_response.json")
        
        ads = normalize_ads(fixture, brand_id="unknown")
        
        assert len(ads) == 0
        assert ads == []

    def test_normalize_ads_preserves_order(self):
        """Test that ads maintain their original order."""
        fixture = load_fixture("searchapi_sample_response.json")
        
        ads = normalize_ads(fixture, brand_id="bowflex")
        
        # First ad should be the video ad
        assert ads[0].display_format == "VIDEO"
        # Second should be single image
        assert ads[1].display_format == "SINGLE_IMAGE"
        # Third should be carousel
        assert ads[2].display_format == "MULTI_IMAGES"

    def test_normalize_ads_handles_missing_ads_key(self):
        """Test graceful handling when 'ads' key is missing."""
        bad_response = {"search_information": {"total_results": 0}}
        
        ads = normalize_ads(bad_response, brand_id="test")
        
        assert ads == []


class TestFetchMetaAds:
    """Test SearchAPI HTTP client."""

    @patch("lumiad_adintel.searchapi_client.httpx.Client")
    def test_fetch_meta_ads_builds_correct_params(self, mock_client_class):
        """Test that fetch_meta_ads builds correct API params."""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_client_class.return_value.__exit__ = MagicMock(return_value=False)
        
        mock_response = MagicMock()
        mock_response.json.return_value = {"ads": []}
        mock_response.raise_for_status = MagicMock()
        mock_client.get.return_value = mock_response
        
        result = fetch_meta_ads(
            page_id="147194858937",
            country="US",
            start_date=date(2025, 1, 1),
            end_date=date(2025, 3, 31),
            api_key="test_key"
        )
        
        # Verify the GET call was made with correct params
        mock_client.get.assert_called_once()
        call_args = mock_client.get.call_args
        
        assert call_args[0][0] == "https://www.searchapi.io/api/v1/search"
        params = call_args[1]["params"]
        
        assert params["engine"] == "meta_ad_library"
        assert params["page_id"] == "147194858937"
        assert params["country"] == "US"
        assert params["active_status"] == "all"
        assert params["api_key"] == "test_key"
        assert "start_date" in params
        assert "end_date" in params

    @patch("lumiad_adintel.searchapi_client.httpx.Client")
    def test_fetch_meta_ads_returns_json_response(self, mock_client_class):
        """Test that fetch_meta_ads returns the JSON response."""
        mock_client = MagicMock()
        mock_client_class.return_value.__enter__ = MagicMock(return_value=mock_client)
        mock_client_class.return_value.__exit__ = MagicMock(return_value=False)
        
        expected_response = {"ads": [{"ad_archive_id": "123"}], "search_information": {}}
        mock_response = MagicMock()
        mock_response.json.return_value = expected_response
        mock_response.raise_for_status = MagicMock()
        mock_client.get.return_value = mock_response
        
        result = fetch_meta_ads(
            page_id="123",
            country="US",
            start_date=date(2025, 1, 1),
            end_date=date(2025, 3, 31),
            api_key="test_key"
        )
        
        assert result == expected_response


class TestExtractUrls:
    """Test URL extraction from ad data."""

    def test_extract_image_urls_from_images_array(self):
        """Test extracting image URLs from images array."""
        fixture = load_fixture("searchapi_sample_response.json")
        ad_data = fixture["ads"][1]  # Image ad
        
        ad_raw = normalize_single_ad(ad_data, brand_id="test")
        
        # Should extract from images array
        assert len(ad_raw.image_urls) >= 1
        assert any("image456" in url for url in ad_raw.image_urls)

    def test_extract_video_urls_from_videos_array(self):
        """Test extracting video URLs from videos array."""
        fixture = load_fixture("searchapi_sample_response.json")
        ad_data = fixture["ads"][0]  # Video ad
        
        ad_raw = normalize_single_ad(ad_data, brand_id="test")
        
        assert len(ad_raw.video_urls) >= 1
        assert any("video123" in url for url in ad_raw.video_urls)

    def test_extract_link_url_from_cards(self):
        """Test extracting link_url from cards array."""
        fixture = load_fixture("searchapi_sample_response.json")
        ad_data = fixture["ads"][0]  # Has cards with link_url
        
        ad_raw = normalize_single_ad(ad_data, brand_id="test")
        
        assert ad_raw.link_url == "https://www.bowflex.com/max-trainer"


class TestDCODetection:
    """Test DCO (Dynamic Creative Optimization) detection."""

    def test_is_catalog_template_detects_placeholders(self):
        """Test detection of catalog template placeholders."""
        assert _is_catalog_template("{{product.name}}") is True
        assert _is_catalog_template("{{product.brand}}") is True
        assert _is_catalog_template("Buy the {{product.name}} today!") is True
        assert _is_catalog_template("Check out {{custom.field}}") is True

    def test_is_catalog_template_returns_false_for_normal_text(self):
        """Test that normal text is not flagged as catalog template."""
        assert _is_catalog_template("Buy now and save 30%!") is False
        assert _is_catalog_template("Transform your home gym") is False
        assert _is_catalog_template("") is False
        assert _is_catalog_template(None) is False

    def test_normalize_dco_ad_sets_is_dco_true(self):
        """Test that DCO ads have is_dco=True."""
        dco_ad_data = {
            "ad_archive_id": "123456789",
            "page_id": "147194858937",
            "start_date": "2025-01-01T00:00:00Z",
            "is_active": True,
            "publisher_platform": ["FACEBOOK"],
            "snapshot": {
                "page_id": "147194858937",
                "page_name": "Test Brand",
                "display_format": "DCO",
                "body": {"text": "{{product.brand}}"},
                "title": "{{product.name}}",
                "cta_type": "SHOP_NOW",
                "cards": [
                    {"body": "Real ad copy here", "original_image_url": "https://example.com/img.jpg"}
                ]
            }
        }
        
        ad_raw = normalize_single_ad(dco_ad_data, brand_id="test")
        
        assert ad_raw.is_dco is True
        assert ad_raw.is_catalog_template is True  # Has {{product.name}} in title

    def test_normalize_non_dco_ad_sets_is_dco_false(self):
        """Test that non-DCO ads have is_dco=False."""
        fixture = load_fixture("searchapi_sample_response.json")
        ad_data = fixture["ads"][0]  # VIDEO ad, not DCO
        
        ad_raw = normalize_single_ad(ad_data, brand_id="test")
        
        assert ad_raw.is_dco is False
        assert ad_raw.is_catalog_template is False

    def test_dco_ad_with_video_in_cards(self):
        """Test DCO ad with video URLs in cards is correctly classified."""
        dco_video_ad_data = {
            "ad_archive_id": "987654321",
            "page_id": "147194858937",
            "start_date": "2025-01-01T00:00:00Z",
            "is_active": True,
            "publisher_platform": ["FACEBOOK"],
            "snapshot": {
                "page_id": "147194858937",
                "page_name": "Test Brand",
                "display_format": "DCO",
                "body": {"text": "{{product.brand}}"},
                "cta_type": "SHOP_NOW",
                "cards": [
                    {
                        "body": "Real ad copy",
                        "video_hd_url": "https://video.example.com/ad.mp4",
                        "video_sd_url": "https://video.example.com/ad_sd.mp4"
                    },
                    {
                        "body": "Another variant",
                        "video_hd_url": "https://video.example.com/ad2.mp4"
                    }
                ]
            }
        }
        
        ad_raw = normalize_single_ad(dco_video_ad_data, brand_id="test")
        
        assert ad_raw.is_dco is True
        assert len(ad_raw.video_urls) >= 2
        # DCO with video should be classified as video
        creative_format = derive_creative_format(
            ad_raw.display_format,
            has_video=len(ad_raw.video_urls) > 0,
            num_cards=2,
            has_image=False
        )
        assert creative_format == "video"

    def test_dco_image_ad_not_carousel(self):
        """Test DCO image ad with multiple cards is 'image' not 'carousel'."""
        dco_image_ad_data = {
            "ad_archive_id": "111222333",
            "page_id": "147194858937",
            "start_date": "2025-01-01T00:00:00Z",
            "is_active": True,
            "publisher_platform": ["FACEBOOK"],
            "snapshot": {
                "page_id": "147194858937",
                "page_name": "Test Brand",
                "display_format": "DCO",
                "body": {"text": "{{product.brand}}"},
                "cta_type": "SHOP_NOW",
                "cards": [
                    {"body": "Variant 1", "original_image_url": "https://example.com/img1.jpg"},
                    {"body": "Variant 2", "original_image_url": "https://example.com/img2.jpg"},
                    {"body": "Variant 3", "original_image_url": "https://example.com/img3.jpg"},
                ]
            }
        }
        
        ad_raw = normalize_single_ad(dco_image_ad_data, brand_id="test")
        
        assert ad_raw.is_dco is True
        assert len(ad_raw.image_urls) == 3
        assert len(ad_raw.video_urls) == 0
        
        # Key test: DCO with 3 image cards should be IMAGE, not carousel
        creative_format = derive_creative_format(
            ad_raw.display_format,
            has_video=False,
            num_cards=3,
            has_image=True
        )
        assert creative_format == "image"  # NOT carousel!

