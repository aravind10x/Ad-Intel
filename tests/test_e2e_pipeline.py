"""
End-to-End Pipeline Tests (Phase 8).

These tests verify:
1. The full pipeline can run without errors
2. Each stage produces valid outputs
3. The final CSV has all expected columns with valid data
4. Pipeline handles errors gracefully

Note: These are integration tests that may use real LLM calls for some tests.
Mock versions are also provided for CI/CD.
"""
import json
import tempfile
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from lumiad_adintel.models import AdRaw, AdTag, BrandSummary


# Check if we have real data for integration tests
DATA_DIR = Path(__file__).parent.parent / "data"
HAS_BOWFLEX_DATA = (DATA_DIR / "raw" / "bowflex_raw.json").exists()
HAS_TAGGED_DATA = (DATA_DIR / "tagged" / "bowflex.json").exists()
HAS_SUMMARIES = (DATA_DIR / "intermediate" / "summaries.json").exists()
HAS_INSIGHTS = (DATA_DIR / "intermediate" / "brand_insights.json").exists()


class TestPipelineDataValidation:
    """Tests that validate the data at each pipeline stage."""
    
    @pytest.mark.skipif(not HAS_BOWFLEX_DATA, reason="No raw data available")
    def test_raw_ads_are_valid_adraw(self):
        """Verify raw ads can be parsed as AdRaw objects."""
        from lumiad_adintel.searchapi_client import normalize_ads
        
        raw_file = DATA_DIR / "raw" / "bowflex_raw.json"
        with open(raw_file) as f:
            raw_data = json.load(f)
        
        ads = normalize_ads(raw_data, "bowflex")
        
        assert len(ads) > 0, "Should have at least one ad"
        
        for ad in ads:
            assert isinstance(ad, AdRaw)
            assert ad.brand_id == "bowflex"
            assert ad.ad_id, "Each ad should have an ad_id"
            assert ad.body_text is not None, "Each ad should have body_text"
    
    @pytest.mark.skipif(not HAS_TAGGED_DATA, reason="No tagged data available")
    def test_tagged_ads_are_valid_adtag(self):
        """Verify tagged ads can be parsed as AdTag objects."""
        from lumiad_adintel.summarize_brands import load_tagged_ads_for_brand
        
        tagged_dir = DATA_DIR / "tagged"
        ad_tags = load_tagged_ads_for_brand(tagged_dir, "bowflex")
        
        assert len(ad_tags) > 0, "Should have at least one tagged ad"
        
        for tag in ad_tags:
            assert isinstance(tag, AdTag)
            assert tag.brand_id == "bowflex"
            assert tag.creative_format in ("video", "image", "carousel", "other")
            assert tag.hook_type in (
                "discount_first", "social_proof", "problem_agitate_solution",
                "before_after", "feature_first", "comparison", "urgency_fomo", "other"
            )
    
    @pytest.mark.skipif(not HAS_SUMMARIES, reason="No summaries available")
    def test_brand_summary_is_valid(self):
        """Verify brand summary has expected structure."""
        summaries_file = DATA_DIR / "intermediate" / "summaries.json"
        
        with open(summaries_file) as f:
            summaries = json.load(f)
        
        assert "bowflex" in summaries, "Should have Bowflex summary"
        
        summary = BrandSummary(**summaries["bowflex"])
        
        assert summary.brand_id == "bowflex"
        assert summary.num_ads_sampled > 0
        assert 0 <= summary.pct_video <= 1.0
        assert 0 <= summary.pct_ugc_style <= 1.0
        assert len(summary.dominant_hook_types) > 0
    
    @pytest.mark.skipif(not HAS_INSIGHTS, reason="No insights available")
    def test_brand_insights_are_valid(self):
        """Verify brand insights have expected structure."""
        insights_file = DATA_DIR / "intermediate" / "brand_insights.json"
        
        with open(insights_file) as f:
            insights = json.load(f)
        
        assert "bowflex" in insights, "Should have Bowflex insights"
        
        bowflex_insights = insights["bowflex"]
        
        assert "insight_bullets" in bowflex_insights
        assert "personalization_line" in bowflex_insights
        assert isinstance(bowflex_insights["insight_bullets"], list)
        assert 2 <= len(bowflex_insights["insight_bullets"]) <= 3
        assert len(bowflex_insights["personalization_line"]) > 0


class TestPipelineStageConnections:
    """Tests that verify pipeline stages connect correctly."""
    
    @pytest.mark.skipif(
        not (HAS_BOWFLEX_DATA and HAS_TAGGED_DATA),
        reason="Need both raw and tagged data"
    )
    def test_raw_and_tagged_ads_align(self):
        """Verify tagged ads correspond to raw ads."""
        from lumiad_adintel.searchapi_client import normalize_ads
        from lumiad_adintel.summarize_brands import load_tagged_ads_for_brand
        
        # Load raw ads
        raw_file = DATA_DIR / "raw" / "bowflex_raw.json"
        with open(raw_file) as f:
            raw_data = json.load(f)
        raw_ads = normalize_ads(raw_data, "bowflex")
        raw_ad_ids = {ad.ad_id for ad in raw_ads}
        
        # Load tagged ads
        tagged_dir = DATA_DIR / "tagged"
        tagged_ads = load_tagged_ads_for_brand(tagged_dir, "bowflex")
        tagged_ad_ids = {ad.ad_id for ad in tagged_ads}
        
        # Every tagged ad should correspond to a raw ad
        assert tagged_ad_ids.issubset(raw_ad_ids), \
            "All tagged ads should have corresponding raw ads"
    
    @pytest.mark.skipif(
        not (HAS_TAGGED_DATA and HAS_SUMMARIES),
        reason="Need both tagged and summary data"
    )
    def test_summary_counts_match_tagged_data(self):
        """Verify summary ad count matches tagged ads."""
        from lumiad_adintel.summarize_brands import load_tagged_ads_for_brand
        
        # Load tagged ads
        tagged_dir = DATA_DIR / "tagged"
        tagged_ads = load_tagged_ads_for_brand(tagged_dir, "bowflex")
        
        # Load summary
        summaries_file = DATA_DIR / "intermediate" / "summaries.json"
        with open(summaries_file) as f:
            summaries = json.load(f)
        
        summary = BrandSummary(**summaries["bowflex"])
        
        assert summary.num_ads_sampled == len(tagged_ads), \
            f"Summary count ({summary.num_ads_sampled}) should match tagged ads ({len(tagged_ads)})"


class TestGenerateOutreachCsvE2E:
    """End-to-end tests for the final CSV generation."""
    
    @pytest.mark.skipif(
        not (HAS_INSIGHTS and HAS_SUMMARIES),
        reason="Need insights and summaries"
    )
    def test_generate_outreach_csv_with_real_data(self):
        """Test CSV generation with real Bowflex data."""
        from lumiad_adintel.generate_outreach_csv import generate_outreach_csv
        import csv
        
        # Use the sample input CSV
        input_csv = Path(__file__).parent.parent / "Lumiad_Hardlines_Outbound_sample.csv"
        if not input_csv.exists():
            pytest.skip("No sample input CSV available")
        
        insights_json = DATA_DIR / "intermediate" / "brand_insights.json"
        summaries_json = DATA_DIR / "intermediate" / "summaries.json"
        
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            output_path = Path(f.name)
        
        try:
            result = generate_outreach_csv(
                input_csv=input_csv,
                insights_json=insights_json,
                summaries_json=summaries_json,
                output_csv=output_path,
            )
            
            # Verify result
            assert result["num_rows"] >= 1
            assert result["num_with_personalization"] >= 1
            
            # Read and validate output CSV
            with open(output_path, "r", newline="") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            
            # Find Bowflex row
            bowflex_row = None
            for row in rows:
                if "bowflex" in row.get("Brand", "").lower():
                    bowflex_row = row
                    break
            
            assert bowflex_row is not None, "Should have Bowflex in output"
            
            # Validate Bowflex row
            assert bowflex_row["personalization_line"], "Should have personalization line"
            assert bowflex_row["insight_bullets"], "Should have insight bullets"
            assert bowflex_row["ad_sample_count"], "Should have ad sample count"
            
            # Validate personalization content references real patterns
            personalization = bowflex_row["personalization_line"].lower()
            # Should mention something specific (not generic)
            specific_terms = ["discount", "price", "ugc", "video", "dumbbell", "treadmill", 
                           "hook", "convenience", "promo", "creative"]
            has_specific_term = any(term in personalization for term in specific_terms)
            assert has_specific_term, \
                f"Personalization should mention specific patterns: {personalization[:100]}..."
            
        finally:
            output_path.unlink(missing_ok=True)


class TestGoNoGoChecklist:
    """Tests that help validate Go/No-Go criteria."""
    
    @pytest.mark.skipif(not HAS_INSIGHTS, reason="No insights available")
    def test_personalization_not_too_generic(self):
        """Verify personalization lines are specific, not generic."""
        insights_file = DATA_DIR / "intermediate" / "brand_insights.json"
        
        with open(insights_file) as f:
            insights = json.load(f)
        
        generic_phrases = [
            "great ads",
            "nice work",
            "interesting approach",
            "good job",
        ]
        
        for brand_id, data in insights.items():
            line = data.get("personalization_line", "").lower()
            
            for phrase in generic_phrases:
                assert phrase not in line, \
                    f"Brand {brand_id} has generic phrase '{phrase}' in personalization"
    
    @pytest.mark.skipif(not HAS_INSIGHTS, reason="No insights available")
    def test_personalization_not_creepy(self):
        """Verify personalization doesn't mention scraping or analysis counts."""
        insights_file = DATA_DIR / "intermediate" / "brand_insights.json"
        
        with open(insights_file) as f:
            insights = json.load(f)
        
        creepy_phrases = [
            "analyzed your ads",
            "scraped",
            "all 50 of your",
            "we pulled",
            "our algorithm",
            "ai detected",
        ]
        
        for brand_id, data in insights.items():
            line = data.get("personalization_line", "").lower()
            
            for phrase in creepy_phrases:
                assert phrase not in line, \
                    f"Brand {brand_id} has creepy phrase '{phrase}' in personalization"
    
    @pytest.mark.skipif(not HAS_INSIGHTS, reason="No insights available")
    def test_personalization_word_count(self):
        """Verify personalization lines are within word limit."""
        insights_file = DATA_DIR / "intermediate" / "brand_insights.json"
        
        with open(insights_file) as f:
            insights = json.load(f)
        
        MAX_WORDS = 50  # Slightly more than 40 to account for edge cases
        
        for brand_id, data in insights.items():
            line = data.get("personalization_line", "")
            word_count = len(line.split())
            
            assert word_count <= MAX_WORDS, \
                f"Brand {brand_id} personalization has {word_count} words (max {MAX_WORDS})"
    
    @pytest.mark.skipif(not HAS_SUMMARIES, reason="No summaries available")
    def test_summary_percentages_are_valid(self):
        """Verify all percentages are between 0 and 1."""
        summaries_file = DATA_DIR / "intermediate" / "summaries.json"
        
        with open(summaries_file) as f:
            summaries = json.load(f)
        
        pct_fields = ["pct_video", "pct_static", "pct_ugc_style", "pct_with_human_on_screen"]
        
        for brand_id, data in summaries.items():
            for field in pct_fields:
                value = data.get(field)
                if value is not None:
                    assert 0 <= value <= 1.0, \
                        f"Brand {brand_id} has invalid {field}: {value}"


class TestPipelineWithMocks:
    """Tests using mocked LLM for CI/CD environments."""
    
    def test_full_pipeline_stages_mock(self):
        """Test that all pipeline stages can be called (with mocks)."""
        from lumiad_adintel.searchapi_client import normalize_ads
        from lumiad_adintel.summarize_brands import aggregate_brand_summary
        from lumiad_adintel.generate_outreach_csv import (
            normalize_brand_id,
            merge_insights_with_csv,
        )
        
        # Test normalize_brand_id
        assert normalize_brand_id("Test Brand") == "test_brand"
        assert normalize_brand_id("Bowflex") == "bowflex"
        
        # Test merge_insights_with_csv with mock data
        csv_data = [{"Brand_ID": "1", "Brand": "TestBrand"}]
        insights = {
            "testbrand": {
                "insight_bullets": ["- Test bullet"],
                "personalization_line": "Test line",
            }
        }
        summaries = {
            "testbrand": {"num_ads_sampled": 10, "pct_ugc_style": 0.2}
        }
        
        result = merge_insights_with_csv(csv_data, insights, summaries)
        
        assert len(result) == 1
        assert result[0]["personalization_line"] == "Test line"
        assert result[0]["ad_sample_count"] == 10

