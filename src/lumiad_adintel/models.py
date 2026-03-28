"""
Pydantic data models for ad data pipeline.

This module defines the core data structures for the Lumiad Ad Intel pipeline:
- AdRaw: Normalized representation of SearchAPI Meta Ad Library response
- AdTag: LLM-derived creative intelligence tags per ad
- BrandSummary: Aggregated brand-level metrics and insights
"""
from typing import Literal, Optional
from pydantic import BaseModel, Field


class AdRaw(BaseModel):
    """
    Normalized representation of a single ad from SearchAPI Meta Ad Library.
    
    This model captures the essential fields from SearchAPI's response and
    standardizes them for downstream processing.
    """
    ad_id: str = Field(..., description="Ad archive ID from Meta Ad Library")
    brand_id: str = Field(..., description="Internal brand identifier")
    page_id: str = Field(..., description="Facebook page ID")
    page_name: str = Field(..., description="Facebook page name")
    start_date: str = Field(..., description="Ad start date (ISO 8601)")
    end_date: Optional[str] = Field(None, description="Ad end date (ISO 8601), if ended")
    is_active: bool = Field(..., description="Whether ad is currently active")
    publisher_platforms: list[str] = Field(
        ..., 
        description="Platforms where ad runs (e.g., FACEBOOK, INSTAGRAM)"
    )
    display_format: str = Field(
        ..., 
        description="Meta's display format (e.g., VIDEO, SINGLE_IMAGE, MULTI_IMAGES)"
    )
    body_text: str = Field(..., description="Primary ad copy/text")
    headline: Optional[str] = Field(None, description="Ad headline, if present")
    cta_type: str = Field(..., description="Call-to-action type (e.g., SHOP_NOW, LEARN_MORE)")
    cta_text: Optional[str] = Field(None, description="Call-to-action button text")
    link_url: Optional[str] = Field(None, description="Destination URL for ad click")
    image_urls: list[str] = Field(default_factory=list, description="List of image URLs")
    video_urls: list[str] = Field(default_factory=list, description="List of video URLs")
    video_preview_urls: list[str] = Field(
        default_factory=list, 
        description="List of video preview/thumbnail image URLs"
    )
    
    # DCO (Dynamic Creative Optimization) metadata
    is_dco: bool = Field(
        False, 
        description="Whether ad uses Dynamic Creative Optimization (display_format=DCO)"
    )
    is_catalog_template: bool = Field(
        False,
        description="Whether ad uses catalog template placeholders (e.g., {{product.name}})"
    )


class AdTag(BaseModel):
    """
    LLM-derived creative intelligence tags for a single ad.
    
    This model captures structured insights about ad creative elements, hooks,
    messaging, and value propositions, derived from text and (eventually) visual analysis.
    """
    # Identifiers
    ad_id: str = Field(..., description="Reference to AdRaw.ad_id")
    brand_id: str = Field(..., description="Reference to brand")
    
    # Creative format & visual elements
    creative_format: Literal["video", "image", "carousel", "other"] = Field(
        ..., 
        description="Simplified format classification"
    )
    is_ugc_style: bool = Field(
        False, 
        description="Whether ad appears to be user-generated content style"
    )
    has_human_face: bool = Field(
        False, 
        description="Whether human face(s) are visible/implied"
    )
    num_people_visible: int = Field(
        0, 
        description="Estimated number of people visible in creative"
    )
    has_on_screen_text: bool = Field(
        False, 
        description="Whether text overlays are present on visual"
    )
    
    # Hook & messaging
    hook_type: Literal[
        "discount_first",
        "social_proof",
        "problem_agitate_solution",
        "before_after",
        "feature_first",
        "comparison",
        "urgency_fomo",
        "other"
    ] = Field(..., description="Primary hook/angle used to grab attention")
    
    hook_text_excerpt: Optional[str] = Field(
        None, 
        description="Short quote from the hook (<=20 words)"
    )
    
    message_style: Literal[
        "testimonial",
        "demo",
        "how_to",
        "narrative",
        "offer_led",
        "other"
    ] = Field(..., description="Overall message/storytelling style")
    
    # Value propositions
    value_props: list[str] = Field(
        default_factory=list,
        description="List of value propositions (e.g., price, quality, convenience)"
    )
    primary_value_prop: str = Field(
        "unknown",
        description="The dominant value proposition"
    )
    
    # Context & categorization
    emotional_tone: Literal[
        "excitement",
        "relief",
        "aspiration",
        "trust",
        "fomo",
        "curiosity",
        "neutral",
        "other"
    ] = Field(..., description="Emotional tone of the ad")
    
    product_category: str = Field(
        "unknown",
        description="Product category (e.g., treadmill, massage chair)"
    )
    
    topic_tags: list[str] = Field(
        default_factory=list,
        description="Short semantic tags (e.g., 'home workout', 'joint pain')"
    )
    
    funnel_stage_guess: Literal["prospecting", "retargeting", "unknown"] = Field(
        "unknown",
        description="Likely funnel stage based on messaging"
    )
    
    headline_style: Literal["question", "statement", "listicle", "unknown"] = Field(
        ...,
        description="Style of headline"
    )
    
    # Feature flags
    mentions_discount: bool = Field(False, description="Mentions price discount/sale")
    mentions_social_proof: bool = Field(False, description="Mentions reviews/testimonials/social proof")
    mentions_urgency: bool = Field(False, description="Uses urgency/scarcity language")
    mentions_guarantee: bool = Field(False, description="Mentions guarantee/warranty/refund")
    
    # Schema versioning
    schema_version: int = Field(..., description="Schema version for future evolution")


class BrandSummary(BaseModel):
    """
    Aggregated brand-level metrics derived from multiple AdTag records.
    
    This model captures patterns across a brand's ad portfolio, including
    creative mix, dominant hooks/value props, and approximate catalog coverage.
    """
    # Brand identifiers
    brand_id: str = Field(..., description="Internal brand identifier")
    brand_name: str = Field(..., description="Brand display name")
    
    # Time period
    period_start: str = Field(..., description="Start of analysis period (ISO date)")
    period_end: str = Field(..., description="End of analysis period (ISO date)")
    
    # Sample size
    num_ads_sampled: int = Field(..., description="Number of ads analyzed")
    num_active_ads: int = Field(..., description="Number of currently active ads")
    
    # Creative mix percentages
    pct_video: Optional[float] = Field(None, description="Percentage of video ads")
    pct_static: Optional[float] = Field(None, description="Percentage of static image ads")
    pct_ugc_style: Optional[float] = Field(None, description="Percentage with UGC style")
    pct_with_human_on_screen: Optional[float] = Field(
        None, 
        description="Percentage with human faces visible"
    )
    
    # Dominant patterns
    dominant_hook_types: list[dict] = Field(
        default_factory=list,
        description="Top hook types with their shares, e.g., [{'hook_type': 'discount_first', 'share': 0.25}]"
    )
    dominant_value_props: list[dict] = Field(
        default_factory=list,
        description="Top value props with their shares, e.g., [{'value_prop': 'price', 'share': 0.5}]"
    )
    
    # Catalog coverage (optional, heuristic-based)
    approx_sku_count_on_site: Optional[int] = Field(
        None, 
        description="Approximate SKU count on brand's website"
    )
    approx_sku_with_any_ad: Optional[int] = Field(
        None, 
        description="Approximate number of SKUs with at least one ad"
    )
    approx_catalog_coverage_pct: Optional[float] = Field(
        None, 
        description="Approximate percentage of catalog with ad coverage"
    )
    
    # Creative refresh metrics
    creative_refresh_rate_per_month: Optional[float] = Field(
        None, 
        description="Average number of new ads launched per month"
    )
    num_ads_older_than_60d_still_active: Optional[int] = Field(
        None, 
        description="Number of ads older than 60 days still running"
    )
