"""
Tests for Phase 7 - Outreach CSV Generation.

These tests verify that:
1. The generate_outreach_csv module correctly merges input CSV with brand insights
2. Output CSV contains original columns plus new personalization columns
3. Brand ID matching works correctly (case-insensitive normalization)
4. Brands without insights are handled gracefully
"""
import csv
import json
import tempfile
from pathlib import Path

import pytest

from lumiad_adintel.generate_outreach_csv import (
    generate_outreach_csv,
    normalize_brand_id,
    load_insights,
    load_summaries,
    merge_insights_with_csv,
)


FIXTURES_DIR = Path(__file__).parent / "fixtures"


class TestNormalizeBrandId:
    """Tests for brand ID normalization."""
    
    def test_lowercase_conversion(self):
        """Brand names should be converted to lowercase."""
        assert normalize_brand_id("Bowflex") == "bowflex"
        assert normalize_brand_id("NordicTrack") == "nordictrack"
        assert normalize_brand_id("UPPERCASE") == "uppercase"
    
    def test_whitespace_handling(self):
        """Whitespace should be replaced with underscores."""
        assert normalize_brand_id("Test Brand") == "test_brand"
        assert normalize_brand_id("Another  Brand") == "another_brand"
    
    def test_special_characters(self):
        """Special characters should be removed or handled."""
        assert normalize_brand_id("Brand-Name") == "brand_name"
        assert normalize_brand_id("Brand.Name") == "brand_name"
    
    def test_already_normalized(self):
        """Already normalized IDs should remain unchanged."""
        assert normalize_brand_id("bowflex") == "bowflex"
        assert normalize_brand_id("test_brand") == "test_brand"


class TestLoadInsights:
    """Tests for loading brand insights from JSON."""
    
    def test_load_valid_insights(self):
        """Should load insights from valid JSON file."""
        insights_path = FIXTURES_DIR / "brand_insights_sample.json"
        insights = load_insights(insights_path)
        
        assert isinstance(insights, dict)
        assert "testbrand" in insights
        assert "anotherbrand" in insights
        assert "insight_bullets" in insights["testbrand"]
        assert "personalization_line" in insights["testbrand"]
    
    def test_load_nonexistent_file_raises(self):
        """Should raise FileNotFoundError for missing file."""
        with pytest.raises(FileNotFoundError):
            load_insights(Path("/nonexistent/path.json"))


class TestLoadSummaries:
    """Tests for loading brand summaries from JSON."""
    
    def test_load_valid_summaries(self):
        """Should load summaries from valid JSON file."""
        summaries_path = FIXTURES_DIR / "summaries_sample.json"
        summaries = load_summaries(summaries_path)
        
        assert isinstance(summaries, dict)
        assert "testbrand" in summaries
        assert "num_ads_sampled" in summaries["testbrand"]
        assert "pct_ugc_style" in summaries["testbrand"]
    
    def test_load_nonexistent_returns_empty(self):
        """Should return empty dict for missing optional summaries file."""
        summaries = load_summaries(Path("/nonexistent/path.json"))
        assert summaries == {}


class TestMergeInsightsWithCsv:
    """Tests for merging insights into CSV data."""
    
    def test_merge_basic(self):
        """Should correctly merge insights with CSV rows."""
        csv_data = [
            {
                "Brand_ID": "1",
                "Brand": "TestBrand",
                "Description": "Test description",
                "URL": "https://test.com",
            }
        ]
        insights = {
            "testbrand": {
                "insight_bullets": ["- Bullet 1", "- Bullet 2"],
                "personalization_line": "Test personalization line.",
            }
        }
        summaries = {
            "testbrand": {
                "num_ads_sampled": 25,
                "pct_ugc_style": 0.12,
                "approx_catalog_coverage_pct": None,
            }
        }
        
        result = merge_insights_with_csv(csv_data, insights, summaries)
        
        assert len(result) == 1
        row = result[0]
        
        # Original columns preserved
        assert row["Brand_ID"] == "1"
        assert row["Brand"] == "TestBrand"
        assert row["Description"] == "Test description"
        
        # New columns added
        assert row["personalization_line"] == "Test personalization line."
        assert "- Bullet 1" in row["insight_bullets"]
        assert row["ad_sample_count"] == 25
        assert row["pct_ugc_style"] == 0.12
    
    def test_merge_missing_insights(self):
        """Should handle brands without insights gracefully."""
        csv_data = [
            {"Brand_ID": "1", "Brand": "UnknownBrand", "URL": "https://unknown.com"}
        ]
        insights = {}
        summaries = {}
        
        result = merge_insights_with_csv(csv_data, insights, summaries)
        
        assert len(result) == 1
        row = result[0]
        
        # Original columns preserved
        assert row["Brand"] == "UnknownBrand"
        
        # New columns should be empty/None
        assert row["personalization_line"] == ""
        assert row["insight_bullets"] == ""
        assert row["ad_sample_count"] is None
    
    def test_merge_multiple_brands(self):
        """Should correctly handle multiple brands with mixed insight availability."""
        csv_data = [
            {"Brand_ID": "1", "Brand": "TestBrand", "URL": "https://test.com"},
            {"Brand_ID": "2", "Brand": "AnotherBrand", "URL": "https://another.com"},
            {"Brand_ID": "3", "Brand": "NoBrand", "URL": "https://nobrand.com"},
        ]
        insights = {
            "testbrand": {
                "insight_bullets": ["- Test bullet"],
                "personalization_line": "Test line.",
            },
            "anotherbrand": {
                "insight_bullets": ["- Another bullet"],
                "personalization_line": "Another line.",
            },
        }
        summaries = {}
        
        result = merge_insights_with_csv(csv_data, insights, summaries)
        
        assert len(result) == 3
        
        # TestBrand has insights
        assert result[0]["personalization_line"] == "Test line."
        
        # AnotherBrand has insights
        assert result[1]["personalization_line"] == "Another line."
        
        # NoBrand has no insights
        assert result[2]["personalization_line"] == ""


class TestGenerateOutreachCsv:
    """Integration tests for the full CSV generation flow."""
    
    def test_generate_outreach_csv_full(self):
        """Should generate output CSV with all expected columns."""
        input_csv = FIXTURES_DIR / "outreach_input_sample.csv"
        insights_json = FIXTURES_DIR / "brand_insights_sample.json"
        summaries_json = FIXTURES_DIR / "summaries_sample.json"
        
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            output_path = Path(f.name)
        
        try:
            result = generate_outreach_csv(
                input_csv=input_csv,
                insights_json=insights_json,
                summaries_json=summaries_json,
                output_csv=output_path,
            )
            
            # Check return value
            assert result["num_rows"] == 3
            assert result["num_with_personalization"] == 2
            assert output_path.exists()
            
            # Read and verify output CSV
            with open(output_path, "r", newline="") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            
            # Verify row count
            assert len(rows) == 3
            
            # Verify original columns preserved
            assert rows[0]["Brand"] == "TestBrand"
            assert rows[1]["Brand"] == "AnotherBrand"
            assert rows[2]["Brand"] == "NoBrand"
            
            # Verify new columns added
            assert "personalization_line" in rows[0]
            assert "insight_bullets" in rows[0]
            assert "ad_sample_count" in rows[0]
            assert "pct_ugc_style" in rows[0]
            
            # Verify TestBrand has correct personalization
            assert "discount" in rows[0]["personalization_line"].lower()
            
            # Verify AnotherBrand has correct personalization
            assert "testimonial" in rows[1]["personalization_line"].lower()
            
            # Verify NoBrand has empty personalization
            assert rows[2]["personalization_line"] == ""
            
        finally:
            output_path.unlink(missing_ok=True)
    
    def test_generate_outreach_csv_without_summaries(self):
        """Should work even without summaries file (optional enrichment)."""
        input_csv = FIXTURES_DIR / "outreach_input_sample.csv"
        insights_json = FIXTURES_DIR / "brand_insights_sample.json"
        
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            output_path = Path(f.name)
        
        try:
            result = generate_outreach_csv(
                input_csv=input_csv,
                insights_json=insights_json,
                summaries_json=None,  # No summaries file
                output_csv=output_path,
            )
            
            assert result["num_rows"] == 3
            assert output_path.exists()
            
            # Read and verify output CSV
            with open(output_path, "r", newline="") as f:
                reader = csv.DictReader(f)
                rows = list(reader)
            
            # Should still have personalization columns
            assert rows[0]["personalization_line"] != ""
            
            # Summary-derived columns should be empty/None
            assert rows[0]["ad_sample_count"] == ""
            
        finally:
            output_path.unlink(missing_ok=True)
    
    def test_column_order_preserved(self):
        """Original columns should appear before new columns."""
        input_csv = FIXTURES_DIR / "outreach_input_sample.csv"
        insights_json = FIXTURES_DIR / "brand_insights_sample.json"
        
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            output_path = Path(f.name)
        
        try:
            generate_outreach_csv(
                input_csv=input_csv,
                insights_json=insights_json,
                summaries_json=None,
                output_csv=output_path,
            )
            
            with open(output_path, "r", newline="") as f:
                reader = csv.DictReader(f)
                fieldnames = reader.fieldnames
            
            # Original columns should come first
            assert fieldnames[0] == "Brand_ID"
            assert fieldnames[1] == "Brand"
            
            # New columns should be at the end
            new_columns = {"personalization_line", "insight_bullets", "ad_sample_count", 
                          "pct_ugc_style", "approx_catalog_coverage_pct"}
            for col in new_columns:
                assert col in fieldnames
            
        finally:
            output_path.unlink(missing_ok=True)

