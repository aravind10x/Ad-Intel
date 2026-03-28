"""
Test suite for LLM client contract tests.

These tests validate that:
1. LLM responses are correctly parsed into AdTag objects
2. Invalid enum values are handled (either rejected or coerced)
3. The tagging function produces valid output shapes

Following TDD approach - tests are written first, then implementation.
"""
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

# Add src to path for imports
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

from lumiad_adintel.models import AdRaw, AdTag
from lumiad_adintel.llm_client import (
    parse_tagging_response,
    build_tagging_prompt,
    build_tagging_messages,
    extract_media_for_vision,
    tag_ad,
    SCHEMA_VERSION,
)
from lumiad_adintel.searchapi_client import derive_creative_format


FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict | list:
    """Load a JSON fixture file."""
    with open(FIXTURES_DIR / name) as f:
        return json.load(f)


def load_ad_raw_fixture(index: int = 0) -> AdRaw:
    """Load an AdRaw from the sample fixture."""
    ads_data = load_fixture("ad_raw_sample.json")
    return AdRaw(**ads_data[index])


class TestParseTaggingResponse:
    """Test the LLM response parsing function."""

    def test_parse_valid_discount_ad_response(self):
        """Test parsing a valid LLM response for a discount-focused ad."""
        llm_response = load_fixture("llm_tagging_response_valid.json")
        ad_raw = load_ad_raw_fixture(0)  # Video ad with discount
        
        # Derive creative_format from ad_raw
        creative_format = derive_creative_format(
            ad_raw.display_format,
            has_video=len(ad_raw.video_urls) > 0,
            num_cards=0,
            has_image=len(ad_raw.image_urls) > 0
        )
        
        ad_tag = parse_tagging_response(
            llm_response=llm_response,
            ad_id=ad_raw.ad_id,
            brand_id=ad_raw.brand_id,
            creative_format=creative_format,
        )
        
        # Verify identifiers added by code
        assert ad_tag.ad_id == "1045733057481599"
        assert ad_tag.brand_id == "bowflex"
        assert ad_tag.creative_format == "video"
        assert ad_tag.schema_version == SCHEMA_VERSION
        
        # Verify LLM-derived fields
        assert ad_tag.hook_type == "discount_first"
        assert ad_tag.message_style == "offer_led"
        assert ad_tag.emotional_tone == "excitement"
        assert ad_tag.mentions_discount is True
        assert ad_tag.mentions_urgency is True
        assert ad_tag.primary_value_prop == "price"
        assert "price" in ad_tag.value_props
        assert ad_tag.hook_text_excerpt == "Get 30% off this weekend only!"

    def test_parse_valid_social_proof_ad_response(self):
        """Test parsing a valid LLM response for a social-proof ad."""
        llm_response = load_fixture("llm_tagging_response_social_proof.json")
        ad_raw = load_ad_raw_fixture(1)  # Image ad with social proof
        
        creative_format = derive_creative_format(
            ad_raw.display_format,
            has_video=len(ad_raw.video_urls) > 0,
            num_cards=0,
            has_image=len(ad_raw.image_urls) > 0
        )
        
        ad_tag = parse_tagging_response(
            llm_response=llm_response,
            ad_id=ad_raw.ad_id,
            brand_id=ad_raw.brand_id,
            creative_format=creative_format,
        )
        
        assert ad_tag.ad_id == "2098765432109876"
        assert ad_tag.creative_format == "image"
        assert ad_tag.hook_type == "social_proof"
        assert ad_tag.message_style == "testimonial"
        assert ad_tag.mentions_social_proof is True
        assert ad_tag.mentions_discount is False

    def test_parse_response_invalid_hook_type_raises_error(self):
        """Test that an invalid hook_type raises ValidationError."""
        invalid_response = {
            "is_ugc_style": False,
            "has_human_face": False,
            "num_people_visible": 0,
            "has_on_screen_text": False,
            "hook_type": "crazy_unknown_hook",  # Invalid!
            "hook_text_excerpt": "Some text",
            "message_style": "offer_led",
            "value_props": ["price"],
            "primary_value_prop": "price",
            "emotional_tone": "excitement",
            "product_category": "unknown",
            "topic_tags": [],
            "funnel_stage_guess": "unknown",
            "headline_style": "statement",
            "mentions_discount": False,
            "mentions_social_proof": False,
            "mentions_urgency": False,
            "mentions_guarantee": False,
        }
        
        with pytest.raises(ValidationError) as exc_info:
            parse_tagging_response(
                llm_response=invalid_response,
                ad_id="123",
                brand_id="test",
                creative_format="video",
            )
        assert "hook_type" in str(exc_info.value)

    def test_parse_response_invalid_emotional_tone_raises_error(self):
        """Test that an invalid emotional_tone raises ValidationError."""
        invalid_response = {
            "is_ugc_style": False,
            "has_human_face": False,
            "num_people_visible": 0,
            "has_on_screen_text": False,
            "hook_type": "discount_first",
            "hook_text_excerpt": "Some text",
            "message_style": "offer_led",
            "value_props": ["price"],
            "primary_value_prop": "price",
            "emotional_tone": "super_happy_crazy",  # Invalid!
            "product_category": "unknown",
            "topic_tags": [],
            "funnel_stage_guess": "unknown",
            "headline_style": "statement",
            "mentions_discount": False,
            "mentions_social_proof": False,
            "mentions_urgency": False,
            "mentions_guarantee": False,
        }
        
        with pytest.raises(ValidationError) as exc_info:
            parse_tagging_response(
                llm_response=invalid_response,
                ad_id="123",
                brand_id="test",
                creative_format="image",
            )
        assert "emotional_tone" in str(exc_info.value)

    def test_parse_response_invalid_message_style_raises_error(self):
        """Test that an invalid message_style raises ValidationError."""
        invalid_response = {
            "is_ugc_style": False,
            "has_human_face": False,
            "num_people_visible": 0,
            "has_on_screen_text": False,
            "hook_type": "discount_first",
            "hook_text_excerpt": "Some text",
            "message_style": "invalid_style",  # Invalid!
            "value_props": ["price"],
            "primary_value_prop": "price",
            "emotional_tone": "excitement",
            "product_category": "unknown",
            "topic_tags": [],
            "funnel_stage_guess": "unknown",
            "headline_style": "statement",
            "mentions_discount": False,
            "mentions_social_proof": False,
            "mentions_urgency": False,
            "mentions_guarantee": False,
        }
        
        with pytest.raises(ValidationError) as exc_info:
            parse_tagging_response(
                llm_response=invalid_response,
                ad_id="123",
                brand_id="test",
                creative_format="image",
            )
        assert "message_style" in str(exc_info.value)

    def test_parse_response_booleans_are_actual_booleans(self):
        """Test that boolean fields are actual booleans, not strings."""
        llm_response = load_fixture("llm_tagging_response_valid.json")
        
        ad_tag = parse_tagging_response(
            llm_response=llm_response,
            ad_id="123",
            brand_id="test",
            creative_format="video",
        )
        
        assert isinstance(ad_tag.is_ugc_style, bool)
        assert isinstance(ad_tag.has_human_face, bool)
        assert isinstance(ad_tag.has_on_screen_text, bool)
        assert isinstance(ad_tag.mentions_discount, bool)
        assert isinstance(ad_tag.mentions_social_proof, bool)
        assert isinstance(ad_tag.mentions_urgency, bool)
        assert isinstance(ad_tag.mentions_guarantee, bool)

    def test_parse_response_with_missing_optional_fields_uses_defaults(self):
        """Test that missing optional fields use sensible defaults."""
        minimal_response = {
            "is_ugc_style": False,
            "has_human_face": False,
            "num_people_visible": 0,
            "has_on_screen_text": False,
            "hook_type": "feature_first",
            "message_style": "demo",
            "value_props": [],
            "emotional_tone": "neutral",
            "funnel_stage_guess": "unknown",
            "headline_style": "unknown",
            "mentions_discount": False,
            "mentions_social_proof": False,
            "mentions_urgency": False,
            "mentions_guarantee": False,
            # Missing: hook_text_excerpt, primary_value_prop, product_category, topic_tags
        }
        
        ad_tag = parse_tagging_response(
            llm_response=minimal_response,
            ad_id="123",
            brand_id="test",
            creative_format="image",
        )
        
        # Should use defaults for missing fields
        assert ad_tag.hook_text_excerpt is None
        assert ad_tag.primary_value_prop == "unknown"
        assert ad_tag.product_category == "unknown"
        assert ad_tag.topic_tags == []


class TestBuildTaggingPrompt:
    """Test the prompt building function."""

    def test_build_prompt_contains_ad_data(self):
        """Test that the prompt contains the ad's key data."""
        ad_raw = load_ad_raw_fixture(0)
        creative_format = "video"
        
        system_msg, user_msg = build_tagging_prompt(ad_raw, creative_format)
        
        # System message should set up the analyst role
        assert "advertising analyst" in system_msg.lower() or "analyst" in system_msg.lower()
        assert "DTC" in system_msg or "dtc" in system_msg.lower()
        
        # User message should contain ad data
        assert ad_raw.body_text in user_msg
        assert ad_raw.headline in user_msg
        assert ad_raw.cta_type in user_msg
        assert ad_raw.display_format in user_msg
        assert creative_format in user_msg
        assert ad_raw.page_name in user_msg

    def test_build_prompt_handles_missing_headline(self):
        """Test prompt building when headline is None."""
        ad_data = load_fixture("ad_raw_sample.json")[0]
        ad_data["headline"] = None
        ad_raw = AdRaw(**ad_data)
        
        system_msg, user_msg = build_tagging_prompt(ad_raw, "video")
        
        # Should not raise and should handle None gracefully
        assert ad_raw.body_text in user_msg
        # Empty or placeholder should appear for headline
        assert "headline" in user_msg.lower()

    def test_build_prompt_handles_missing_link_url(self):
        """Test prompt building when link_url is None."""
        ad_data = load_fixture("ad_raw_sample.json")[0]
        ad_data["link_url"] = None
        ad_raw = AdRaw(**ad_data)
        
        system_msg, user_msg = build_tagging_prompt(ad_raw, "video")
        
        # Should not raise
        assert ad_raw.body_text in user_msg

    def test_build_prompt_includes_json_schema_instructions(self):
        """Test that prompt includes instructions for JSON output."""
        ad_raw = load_ad_raw_fixture(0)
        
        system_msg, user_msg = build_tagging_prompt(ad_raw, "video")
        
        # Should request JSON output
        assert "json" in user_msg.lower() or "JSON" in user_msg


class TestTagAdIntegration:
    """Integration tests for the tag_ad function with mocked LLM."""

    @patch("lumiad_adintel.llm_client.get_openai_client")
    def test_tag_ad_with_mocked_llm_returns_valid_adtag(self, mock_get_client):
        """Test tag_ad returns valid AdTag when LLM returns good response."""
        # Set up mock
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(
            load_fixture("llm_tagging_response_valid.json")
        )
        mock_client.chat.completions.create.return_value = mock_response
        
        ad_raw = load_ad_raw_fixture(0)
        
        ad_tag = tag_ad(ad_raw)
        
        # Verify result
        assert isinstance(ad_tag, AdTag)
        assert ad_tag.ad_id == ad_raw.ad_id
        assert ad_tag.brand_id == ad_raw.brand_id
        assert ad_tag.creative_format == "video"
        assert ad_tag.schema_version == SCHEMA_VERSION
        assert ad_tag.hook_type == "discount_first"

    @patch("lumiad_adintel.llm_client.get_openai_client")
    def test_tag_ad_with_image_creative_format(self, mock_get_client):
        """Test tag_ad correctly derives 'image' creative_format."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        mock_response.choices[0].message.content = json.dumps(
            load_fixture("llm_tagging_response_social_proof.json")
        )
        mock_client.chat.completions.create.return_value = mock_response
        
        ad_raw = load_ad_raw_fixture(1)  # Image ad
        
        ad_tag = tag_ad(ad_raw)
        
        assert ad_tag.creative_format == "image"

    @patch("lumiad_adintel.llm_client.get_openai_client")
    def test_tag_ad_with_carousel_creative_format(self, mock_get_client):
        """Test tag_ad correctly derives 'carousel' creative_format."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        # For carousel, we can reuse the social proof response
        llm_response = load_fixture("llm_tagging_response_social_proof.json")
        llm_response["hook_type"] = "before_after"
        mock_response.choices[0].message.content = json.dumps(llm_response)
        mock_client.chat.completions.create.return_value = mock_response
        
        ad_raw = load_ad_raw_fixture(2)  # Carousel ad (MULTI_IMAGES)
        
        ad_tag = tag_ad(ad_raw)
        
        assert ad_tag.creative_format == "carousel"

    @patch("lumiad_adintel.llm_client.get_openai_client")
    def test_tag_ad_raises_on_invalid_llm_response(self, mock_get_client):
        """Test tag_ad raises ValidationError when LLM returns invalid response."""
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        
        mock_response = MagicMock()
        mock_response.choices = [MagicMock()]
        # Invalid hook_type
        mock_response.choices[0].message.content = json.dumps({
            "is_ugc_style": False,
            "has_human_face": False,
            "num_people_visible": 0,
            "has_on_screen_text": False,
            "hook_type": "INVALID_HOOK",  # Invalid!
            "message_style": "demo",
            "value_props": [],
            "primary_value_prop": "unknown",
            "emotional_tone": "neutral",
            "product_category": "unknown",
            "topic_tags": [],
            "funnel_stage_guess": "unknown",
            "headline_style": "unknown",
            "mentions_discount": False,
            "mentions_social_proof": False,
            "mentions_urgency": False,
            "mentions_guarantee": False,
        })
        mock_client.chat.completions.create.return_value = mock_response
        
        ad_raw = load_ad_raw_fixture(0)
        
        with pytest.raises(ValidationError):
            tag_ad(ad_raw)


class TestCreativeFormatDerivation:
    """Test creative_format derivation used in tagging."""

    def test_video_ad_gets_video_format(self):
        """Test that video ads get creative_format='video'."""
        ad_raw = load_ad_raw_fixture(0)  # VIDEO display_format
        
        creative_format = derive_creative_format(
            ad_raw.display_format,
            has_video=len(ad_raw.video_urls) > 0,
            num_cards=0,
            has_image=len(ad_raw.image_urls) > 0
        )
        
        assert creative_format == "video"

    def test_single_image_ad_gets_image_format(self):
        """Test that single image ads get creative_format='image'."""
        ad_raw = load_ad_raw_fixture(1)  # SINGLE_IMAGE display_format
        
        creative_format = derive_creative_format(
            ad_raw.display_format,
            has_video=len(ad_raw.video_urls) > 0,
            num_cards=0,
            has_image=len(ad_raw.image_urls) > 0
        )
        
        assert creative_format == "image"

    def test_multi_images_ad_gets_carousel_format(self):
        """Test that multi-image ads get creative_format='carousel'."""
        ad_raw = load_ad_raw_fixture(2)  # MULTI_IMAGES display_format
        
        creative_format = derive_creative_format(
            ad_raw.display_format,
            has_video=len(ad_raw.video_urls) > 0,
            num_cards=len(ad_raw.image_urls),
            has_image=len(ad_raw.image_urls) > 0
        )
        
        assert creative_format == "carousel"


class TestExtractMediaForVision:
    """Test image extraction for multimodal vision analysis."""

    def test_video_ad_uses_preview_urls(self):
        """Test that video ads use video_preview_urls for vision."""
        ad_raw = load_ad_raw_fixture(0)  # Video ad with preview URLs
        
        urls = extract_media_for_vision(ad_raw, "video")
        
        assert len(urls) >= 1
        assert urls[0] == ad_raw.video_preview_urls[0]

    def test_image_ad_uses_image_urls(self):
        """Test that image ads use image_urls for vision."""
        ad_raw = load_ad_raw_fixture(1)  # Image ad
        
        urls = extract_media_for_vision(ad_raw, "image")
        
        assert len(urls) >= 1
        assert urls[0] == ad_raw.image_urls[0]

    def test_carousel_ad_takes_first_middle_last(self):
        """Test that carousel ads extract first, middle, last images."""
        ad_raw = load_ad_raw_fixture(2)  # Carousel with 2 images
        
        urls = extract_media_for_vision(ad_raw, "carousel")
        
        # With 2 images, should get both
        assert len(urls) == 2
        assert urls[0] == ad_raw.image_urls[0]
        assert urls[1] == ad_raw.image_urls[1]

    def test_returns_empty_when_no_images(self):
        """Test that empty list is returned when no images available."""
        ads_data = load_fixture("ad_raw_sample.json")
        # Modify to have no images
        ads_data[0]["image_urls"] = []
        ads_data[0]["video_preview_urls"] = []
        ad_raw = AdRaw(**ads_data[0])
        
        urls = extract_media_for_vision(ad_raw, "video")
        
        assert urls == []

    def test_limits_to_max_three_images(self):
        """Test that at most 3 images are returned."""
        ads_data = load_fixture("ad_raw_sample.json")
        # Add many preview URLs
        ads_data[0]["video_preview_urls"] = [
            "https://example.com/1.jpg",
            "https://example.com/2.jpg",
            "https://example.com/3.jpg",
            "https://example.com/4.jpg",
            "https://example.com/5.jpg",
        ]
        ad_raw = AdRaw(**ads_data[0])
        
        urls = extract_media_for_vision(ad_raw, "video")
        
        assert len(urls) == 3


class TestBuildTaggingMessages:
    """Test multimodal message building."""

    def test_includes_images_in_user_content(self):
        """Test that images are included in user message content."""
        ad_raw = load_ad_raw_fixture(0)
        image_urls = ["https://example.com/1.jpg", "https://example.com/2.jpg"]
        
        messages = build_tagging_messages(ad_raw, "video", image_urls)
        
        assert len(messages) == 2
        assert messages[0]["role"] == "system"
        assert messages[1]["role"] == "user"
        
        # User content should be a list with text + images
        user_content = messages[1]["content"]
        assert isinstance(user_content, list)
        assert user_content[0]["type"] == "text"
        assert user_content[1]["type"] == "image_url"
        assert user_content[2]["type"] == "image_url"
        assert user_content[1]["image_url"]["url"] == "https://example.com/1.jpg"

    def test_handles_no_images(self):
        """Test that text-only fallback is used when no images."""
        ad_raw = load_ad_raw_fixture(0)
        
        messages = build_tagging_messages(ad_raw, "video", [])
        
        user_content = messages[1]["content"]
        assert isinstance(user_content, list)
        assert len(user_content) == 1  # Only text, no images
        assert user_content[0]["type"] == "text"
        # Should include the text-only note
        assert "No images were provided" in user_content[0]["text"]

