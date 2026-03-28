"""
Phase 4 test suite for batch ad tagging pipeline.

Tests validate that:
1. Batch tagging handles individual ad failures gracefully (logs and continues)
2. Batch tagging produces correct output files with expected AdTag counts
3. Integration test for full batch tagging flow with mocked LLM

Following TDD approach as specified in TESTING.md and IMPLEMENTATION_PLAN.md Phase 4.
"""
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch, call

import pytest
from pydantic import ValidationError

# Add src to path for imports
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from lumiad_adintel.models import AdRaw, AdTag
from lumiad_adintel.llm_client import tag_ads_batch, tag_ad, SCHEMA_VERSION
from lumiad_adintel.tag_ads import (
    load_raw_ads_for_brand,
    save_tagged_ads,
)


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict | list:
    """Load a JSON fixture file."""
    with open(FIXTURES_DIR / name) as f:
        return json.load(f)


def write_raw_fixture(raw_dir: Path, brand_id: str, fixture_name: str = "searchapi_sample_response.json") -> None:
    """Write a committed SearchAPI fixture into a temp raw-data directory."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    payload = load_fixture(fixture_name)
    with open(raw_dir / f"{brand_id}_raw.json", "w") as f:
        json.dump(payload, f)


def create_sample_ad_raw(ad_id: str = "123", brand_id: str = "test_brand") -> AdRaw:
    """Create a sample AdRaw for testing."""
    return AdRaw(
        ad_id=ad_id,
        brand_id=brand_id,
        page_id="12345",
        page_name="Test Brand",
        start_date="2025-01-01T00:00:00Z",
        is_active=True,
        publisher_platforms=["FACEBOOK"],
        display_format="VIDEO",
        body_text="Test ad body text with discount offer!",
        headline="Get 30% off today",
        cta_type="SHOP_NOW",
        video_urls=["https://example.com/video.mp4"],
        video_preview_urls=["https://example.com/preview.jpg"],
    )


def create_valid_llm_response() -> dict:
    """Create a valid LLM response that will pass AdTag validation."""
    return {
        "is_ugc_style": False,
        "has_human_face": True,
        "num_people_visible": 1,
        "has_on_screen_text": True,
        "hook_type": "discount_first",
        "hook_text_excerpt": "Get 30% off today!",
        "message_style": "offer_led",
        "value_props": ["price", "convenience"],
        "primary_value_prop": "price",
        "emotional_tone": "excitement",
        "product_category": "fitness equipment",
        "topic_tags": ["home workout", "discount"],
        "funnel_stage_guess": "prospecting",
        "headline_style": "statement",
        "mentions_discount": True,
        "mentions_social_proof": False,
        "mentions_urgency": True,
        "mentions_guarantee": False,
    }


class TestTagAdsBatchErrorHandling:
    """Test that batch tagging handles errors gracefully."""

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_tag_ads_skips_failed_ad_and_continues(
        self, mock_get_config, mock_get_client
    ):
        """
        Test that batch tagging continues when an individual ad fails.
        
        This is the key requirement from IMPLEMENTATION_PLAN.md Phase 4:
        "if an ad raises during tagging (e.g., LLM parsing failure), 
        the script should log and continue."
        """
        # Set up mock config
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0  # No delay for tests
        mock_get_config.return_value = mock_config
        
        # Set up mock client
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Create 3 ads
        ads = [
            create_sample_ad_raw("ad1", "test"),
            create_sample_ad_raw("ad2", "test"),
            create_sample_ad_raw("ad3", "test"),
        ]
        
        # First ad succeeds, second fails (invalid JSON), third succeeds
        valid_response = create_valid_llm_response()
        invalid_response = {"hook_type": "INVALID_HOOK"}  # Will fail validation
        
        mock_response_1 = MagicMock()
        mock_response_1.choices = [MagicMock()]
        mock_response_1.choices[0].message.content = json.dumps(valid_response)
        
        mock_response_2 = MagicMock()
        mock_response_2.choices = [MagicMock()]
        mock_response_2.choices[0].message.content = json.dumps(invalid_response)
        
        mock_response_3 = MagicMock()
        mock_response_3.choices = [MagicMock()]
        mock_response_3.choices[0].message.content = json.dumps(valid_response)
        
        mock_client.chat.completions.create.side_effect = [
            mock_response_1,  # First ad succeeds
            mock_response_2,  # Second ad fails (retry will also fail)
            mock_response_2,  # Second ad retry fails
            mock_response_3,  # Third ad succeeds
        ]
        
        # Run batch tagging with continue_on_error=True
        results = tag_ads_batch(ads, continue_on_error=True)
        
        # Should have 2 successful results (ad1 and ad3)
        assert len(results) == 2
        assert results[0].ad_id == "ad1"
        assert results[1].ad_id == "ad3"

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_tag_ads_batch_raises_when_continue_on_error_false(
        self, mock_get_config, mock_get_client
    ):
        """Test that batch tagging raises when continue_on_error=False."""
        # Set up mocks
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0
        mock_get_config.return_value = mock_config
        
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Create ads
        ads = [
            create_sample_ad_raw("ad1", "test"),
            create_sample_ad_raw("ad2", "test"),
        ]
        
        # Both fail with invalid response
        invalid_response = {"hook_type": "INVALID_HOOK"}
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(invalid_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        # Should raise when continue_on_error=False
        with pytest.raises(ValidationError):
            tag_ads_batch(ads, continue_on_error=False)

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_tag_ads_batch_handles_all_failures(
        self, mock_get_config, mock_get_client
    ):
        """Test that batch returns empty list when all ads fail."""
        # Set up mocks
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0
        mock_get_config.return_value = mock_config
        
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Create ads
        ads = [
            create_sample_ad_raw("ad1", "test"),
            create_sample_ad_raw("ad2", "test"),
        ]
        
        # All fail with invalid response
        invalid_response = {"hook_type": "INVALID_HOOK"}
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(invalid_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        # Should return empty list, not raise
        results = tag_ads_batch(ads, continue_on_error=True)
        assert len(results) == 0

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_tag_ads_batch_handles_json_decode_error(
        self, mock_get_config, mock_get_client
    ):
        """Test that batch handles JSON decode errors gracefully."""
        # Set up mocks
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0
        mock_get_config.return_value = mock_config
        
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        ads = [create_sample_ad_raw("ad1", "test")]
        
        # Return invalid JSON
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = "not valid json {"
        mock_client.chat.completions.create.return_value = mock_response
        
        # Should handle error and return empty list
        results = tag_ads_batch(ads, continue_on_error=True)
        assert len(results) == 0

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_tag_ads_batch_handles_api_exception(
        self, mock_get_config, mock_get_client
    ):
        """Test that batch handles API exceptions gracefully."""
        # Set up mocks
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0
        mock_get_config.return_value = mock_config
        
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        ads = [
            create_sample_ad_raw("ad1", "test"),
            create_sample_ad_raw("ad2", "test"),
        ]
        
        # First call raises exception, second succeeds
        valid_response = create_valid_llm_response()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_response)
        
        mock_client.chat.completions.create.side_effect = [
            Exception("API Error"),
            mock_response,
        ]
        
        # Should continue and get second ad
        results = tag_ads_batch(ads, continue_on_error=True)
        assert len(results) == 1
        assert results[0].ad_id == "ad2"


class TestTagAdsBatchOutput:
    """Test batch tagging output structure and file persistence."""

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_tag_ads_batch_returns_correct_count(
        self, mock_get_config, mock_get_client
    ):
        """Test that batch returns the expected number of AdTag objects."""
        # Set up mocks
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0
        mock_get_config.return_value = mock_config
        
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Create 5 ads
        ads = [create_sample_ad_raw(f"ad{i}", "test") for i in range(5)]
        
        # All succeed
        valid_response = create_valid_llm_response()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        results = tag_ads_batch(ads, continue_on_error=True)
        
        assert len(results) == 5
        for i, result in enumerate(results):
            assert isinstance(result, AdTag)
            assert result.ad_id == f"ad{i}"
            assert result.schema_version == SCHEMA_VERSION

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_tag_ads_batch_returns_valid_adtags(
        self, mock_get_config, mock_get_client
    ):
        """Test that all returned AdTags have required fields."""
        # Set up mocks
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0
        mock_get_config.return_value = mock_config
        
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        ads = [create_sample_ad_raw("ad1", "test_brand")]
        
        valid_response = create_valid_llm_response()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        results = tag_ads_batch(ads, continue_on_error=True)
        
        assert len(results) == 1
        ad_tag = results[0]
        
        # Check required fields
        assert ad_tag.ad_id == "ad1"
        assert ad_tag.brand_id == "test_brand"
        assert ad_tag.creative_format in ["video", "image", "carousel", "other"]
        assert ad_tag.schema_version == SCHEMA_VERSION
        assert ad_tag.hook_type == "discount_first"
        assert ad_tag.message_style == "offer_led"


class TestSaveTaggedAds:
    """Test the save_tagged_ads function."""

    def test_save_tagged_ads_creates_file(self):
        """Test that save_tagged_ads creates output file."""
        # Load sample AdTags from fixture
        sample_tags_data = load_fixture("adtag_samples_for_aggregation.json")
        tags = [AdTag(**tag_data) for tag_data in sample_tags_data]
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "test_brand.json"
            save_tagged_ads(tags, output_path)
            
            # Verify file exists
            assert output_path.exists()
            
            # Verify content
            with open(output_path) as f:
                saved_data = json.load(f)
            
            assert len(saved_data) == len(tags)
            assert saved_data[0]["ad_id"] == tags[0].ad_id

    def test_save_tagged_ads_creates_parent_dirs(self):
        """Test that save_tagged_ads creates parent directories."""
        sample_tags_data = load_fixture("adtag_samples_for_aggregation.json")
        tags = [AdTag(**tag_data) for tag_data in sample_tags_data[:1]]
        
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "nested" / "dir" / "test_brand.json"
            save_tagged_ads(tags, output_path)
            
            assert output_path.exists()

    def test_save_tagged_ads_empty_list(self):
        """Test that save_tagged_ads handles empty list."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "empty_brand.json"
            save_tagged_ads([], output_path)
            
            assert output_path.exists()
            with open(output_path) as f:
                saved_data = json.load(f)
            assert saved_data == []


class TestLoadRawAdsForBrand:
    """Test the load_raw_ads_for_brand function."""

    def test_load_raw_ads_with_suffix(self, tmp_path):
        """Test loading raw ads with _raw.json suffix."""
        raw_dir = tmp_path / "raw"
        write_raw_fixture(raw_dir, "bowflex")

        ads = load_raw_ads_for_brand(raw_dir, "bowflex")
        
        assert len(ads) > 0
        assert all(isinstance(ad, AdRaw) for ad in ads)
        assert all(ad.brand_id == "bowflex" for ad in ads)

    def test_load_raw_ads_not_found(self):
        """Test that FileNotFoundError is raised for non-existent brand."""
        with tempfile.TemporaryDirectory() as tmpdir:
            raw_dir = Path(tmpdir)
            
            with pytest.raises(FileNotFoundError):
                load_raw_ads_for_brand(raw_dir, "nonexistent_brand")


class TestBatchTaggingIntegration:
    """Integration tests for the full batch tagging pipeline."""

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_full_batch_pipeline_with_mock_llm(
        self, mock_get_config, mock_get_client
    ):
        """
        Integration test: Load raw ads, tag them, save results.
        
        This tests the full Phase 4 workflow with mocked LLM.
        """
        # Set up mocks
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0
        mock_get_config.return_value = mock_config
        
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        valid_response = create_valid_llm_response()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        # Load committed raw fixture through the raw-data helper path
        raw_dir = Path(tempfile.mkdtemp()) / "raw"
        write_raw_fixture(raw_dir, "bowflex")
        ads = load_raw_ads_for_brand(raw_dir, "bowflex")
        
        # Limit to first 3 for faster test
        ads = ads[:3]
        
        # Tag ads
        tagged = tag_ads_batch(ads, continue_on_error=True)
        
        # Should have tagged all ads
        assert len(tagged) == len(ads)
        
        # Save results
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "bowflex.json"
            save_tagged_ads(tagged, output_path)
            
            # Verify file content
            with open(output_path) as f:
                saved_data = json.load(f)
            
            assert len(saved_data) == len(ads)
            for item in saved_data:
                assert "ad_id" in item
                assert "brand_id" in item
                assert "creative_format" in item
                assert "schema_version" in item
                assert item["brand_id"] == "bowflex"

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_batch_pipeline_with_partial_failures(
        self, mock_get_config, mock_get_client
    ):
        """
        Integration test: Verify partial success when some ads fail.
        """
        # Set up mocks
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0
        mock_get_config.return_value = mock_config
        
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        # Load committed raw fixture through the raw-data helper path
        raw_dir = Path(tempfile.mkdtemp()) / "raw"
        write_raw_fixture(raw_dir, "bowflex")
        ads = load_raw_ads_for_brand(raw_dir, "bowflex")[:4]
        
        # Set up: 2 succeed, 2 fail
        valid_response = create_valid_llm_response()
        invalid_response = {"hook_type": "INVALID"}
        
        def create_mock_response(response_data):
            mr = MagicMock()
            mr.choices = [MagicMock()]
            mr.choices[0].message.content = json.dumps(response_data)
            return mr
        
        # Fail on 2nd and 4th ads (and their retries)
        mock_client.chat.completions.create.side_effect = [
            create_mock_response(valid_response),   # ad1 success
            create_mock_response(invalid_response), # ad2 fail
            create_mock_response(invalid_response), # ad2 retry fail
            create_mock_response(valid_response),   # ad3 success
            create_mock_response(invalid_response), # ad4 fail
            create_mock_response(invalid_response), # ad4 retry fail
        ]
        
        # Run batch
        tagged = tag_ads_batch(ads, continue_on_error=True)
        
        # Should have 2 successful tags
        assert len(tagged) == 2
        
        # Verify we can still save the partial results
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "bowflex_partial.json"
            save_tagged_ads(tagged, output_path)
            
            with open(output_path) as f:
                saved_data = json.load(f)
            
            assert len(saved_data) == 2


class TestBatchTaggingEdgeCases:
    """Test edge cases in batch tagging."""

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_batch_empty_ads_list(self, mock_get_config, mock_get_client):
        """Test batch tagging with empty ads list."""
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0
        mock_get_config.return_value = mock_config
        
        results = tag_ads_batch([], continue_on_error=True)
        
        assert results == []

    @patch("lumiad_adintel.llm_client.get_openai_client")
    @patch("lumiad_adintel.llm_client.get_config")
    def test_batch_single_ad(self, mock_get_config, mock_get_client):
        """Test batch tagging with single ad."""
        mock_config = MagicMock()
        mock_config.llm_request_delay_seconds = 0
        mock_get_config.return_value = mock_config
        
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        valid_response = create_valid_llm_response()
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(valid_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        ads = [create_sample_ad_raw("single_ad", "test")]
        results = tag_ads_batch(ads, continue_on_error=True)
        
        assert len(results) == 1
        assert results[0].ad_id == "single_ad"
