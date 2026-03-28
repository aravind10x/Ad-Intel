"""
SearchAPI.io client for Meta Ad Library.

This module provides functions to fetch ads from SearchAPI's Meta Ad Library
endpoint and normalize them into our internal AdRaw format.
"""
import os
from datetime import date
from typing import Optional

import httpx
from loguru import logger

from lumiad_adintel.models import AdRaw


SEARCHAPI_BASE_URL = "https://www.searchapi.io/api/v1/search"
DEFAULT_TIMEOUT = 30.0  # seconds


def derive_creative_format(
    display_format: str, 
    has_video: bool, 
    num_cards: int = 0,
    has_image: bool = False
) -> str:
    """
    Derive simplified creative format from ad assets.
    
    IMPORTANT: For DCO (Dynamic Creative Optimization) ads, the `cards[]` array
    represents optimization variants (different products/copies Meta can choose from),
    NOT a carousel. On a single impression, the user sees ONE card, not all of them.
    
    For non-DCO ads, multiple cards DO represent an actual carousel.
    
    Args:
        display_format: Meta's display_format value (e.g., VIDEO, SINGLE_IMAGE, MULTI_IMAGES, DCO)
        has_video: Whether any video URLs are present
        num_cards: Number of cards in the ad (for non-DCO carousel detection)
        has_image: Whether any image URLs are present
        
    Returns:
        One of: "video", "image", "carousel", "other"
    """
    display_upper = (display_format or "").upper()
    is_dco = display_upper == "DCO"
    
    # Video always wins - user sees video regardless of DCO or not
    if has_video or display_upper == "VIDEO":
        return "video"
    
    # DCO: cards are variants, NOT carousel - classify based on media type only
    if is_dco:
        if has_image:
            return "image"
        # DCO without video or image is truly unknown
        return "other"
    
    # Non-DCO: multiple cards = actual carousel the user swipes through
    if display_upper in ("MULTI_IMAGES", "CAROUSEL") or num_cards > 1:
        return "carousel"
    
    # Single image
    if display_upper == "SINGLE_IMAGE" or has_image or num_cards == 1:
        return "image"
    
    return "other"


def _is_catalog_template(text: str) -> bool:
    """Check if text contains catalog template placeholders."""
    if not text:
        return False
    # Common catalog template patterns
    return "{{product." in text or "{{" in text


def _extract_body_text(snapshot: dict) -> str:
    """Extract body text from snapshot, handling various structures.
    
    For DCO (Dynamic Creative Optimization) ads, the snapshot-level body may contain
    template placeholders like {{product.brand}}. In these cases, we try to get
    the actual body text from the cards array.
    """
    body = snapshot.get("body", {})
    body_text = ""
    
    if isinstance(body, dict):
        body_text = body.get("text", "") or ""
    elif isinstance(body, str):
        body_text = body
    
    # If body text looks like a DCO template, try to get from cards
    if not body_text or "{{" in body_text:
        cards = snapshot.get("cards", [])
        if cards and isinstance(cards, list):
            for card in cards:
                if isinstance(card, dict):
                    card_body = card.get("body", "")
                    # Prefer non-template body text
                    if card_body and "{{" not in card_body:
                        return card_body
            # If all cards have templates, return first non-empty
            for card in cards:
                if isinstance(card, dict) and card.get("body"):
                    return card.get("body", "")
    
    return body_text


def _extract_headline(snapshot: dict) -> Optional[str]:
    """Extract headline/title from snapshot.
    
    For DCO (Dynamic Creative Optimization) ads, the snapshot-level title may contain
    template placeholders like {{product.name}}. In these cases, we try to get
    the actual title from the cards array.
    """
    title = snapshot.get("title")
    
    # If title looks like a DCO template, try to get from cards
    if not title or "{{" in (title or ""):
        cards = snapshot.get("cards", [])
        if cards and isinstance(cards, list):
            for card in cards:
                if isinstance(card, dict):
                    card_title = card.get("title", "")
                    # Prefer non-template title
                    if card_title and "{{" not in card_title:
                        return card_title
            # If all cards have templates, return first non-empty
            for card in cards:
                if isinstance(card, dict) and card.get("title"):
                    return card.get("title", "")
    
    return title


def _extract_link_url(snapshot: dict) -> Optional[str]:
    """Extract the primary link URL from snapshot."""
    # Try cards first (most common for actual landing pages)
    cards = snapshot.get("cards", [])
    if cards and isinstance(cards, list) and len(cards) > 0:
        link_url = cards[0].get("link_url")
        if link_url:
            return link_url
    
    # Fall back to snapshot-level link
    return snapshot.get("link_url")


def _extract_image_urls(snapshot: dict) -> list[str]:
    """Extract all image URLs from snapshot."""
    urls = []
    
    # From images array
    images = snapshot.get("images", [])
    if images and isinstance(images, list):
        for img in images:
            if isinstance(img, dict):
                url = img.get("original_image_url") or img.get("resized_image_url")
                if url:
                    urls.append(url)
    
    # From cards (carousel images)
    cards = snapshot.get("cards", [])
    if cards and isinstance(cards, list):
        for card in cards:
            if isinstance(card, dict):
                url = card.get("original_image_url")
                if url and url not in urls:
                    urls.append(url)
    
    return urls


def _extract_video_urls(snapshot: dict) -> list[str]:
    """Extract all video URLs from snapshot.
    
    Video URLs can appear in multiple places:
    - snapshot.videos[].video_url
    - snapshot.cards[].video_url
    - snapshot.cards[].video_hd_url (preferred for quality)
    - snapshot.cards[].video_sd_url
    """
    urls = []
    seen = set()  # Track unique URLs
    
    def add_url(url: str):
        if url and url not in seen:
            seen.add(url)
            urls.append(url)
    
    # From videos array
    videos = snapshot.get("videos", [])
    if videos and isinstance(videos, list):
        for vid in videos:
            if isinstance(vid, dict):
                add_url(vid.get("video_url"))
    
    # From cards (can contain various video URL fields)
    cards = snapshot.get("cards", [])
    if cards and isinstance(cards, list):
        for card in cards:
            if isinstance(card, dict):
                # Prefer HD, then SD, then generic video_url
                add_url(card.get("video_hd_url"))
                add_url(card.get("video_sd_url"))
                add_url(card.get("video_url"))
    
    return urls


def _extract_video_preview_urls(snapshot: dict) -> list[str]:
    """Extract video preview/thumbnail image URLs from snapshot.
    
    Video preview images are typically in:
    - snapshot.cards[].video_preview_image_url
    
    These are the thumbnail images shown before/during video playback.
    """
    urls = []
    seen = set()
    
    cards = snapshot.get("cards", [])
    if cards and isinstance(cards, list):
        for card in cards:
            if isinstance(card, dict):
                preview_url = card.get("video_preview_image_url")
                if preview_url and preview_url not in seen:
                    seen.add(preview_url)
                    urls.append(preview_url)
    
    return urls


def normalize_single_ad(ad_data: dict, brand_id: str) -> AdRaw:
    """
    Normalize a single ad from SearchAPI format to AdRaw.
    
    Args:
        ad_data: Single ad object from SearchAPI response
        brand_id: Internal brand identifier to associate with the ad
        
    Returns:
        Normalized AdRaw instance
    """
    snapshot = ad_data.get("snapshot", {})
    
    # Extract URLs
    image_urls = _extract_image_urls(snapshot)
    video_urls = _extract_video_urls(snapshot)
    video_preview_urls = _extract_video_preview_urls(snapshot)
    
    # Extract text fields
    body_text = _extract_body_text(snapshot)
    headline = _extract_headline(snapshot)
    display_format = snapshot.get("display_format", "")
    
    # Detect DCO and catalog template
    is_dco = (display_format or "").upper() == "DCO"
    
    # Check for catalog template placeholders in body, headline, or title
    title = snapshot.get("title", "") or ""
    is_catalog = (
        _is_catalog_template(body_text) or 
        _is_catalog_template(headline) or 
        _is_catalog_template(title)
    )
    
    # Build AdRaw
    return AdRaw(
        ad_id=str(ad_data.get("ad_archive_id", "")),
        brand_id=brand_id,
        page_id=str(ad_data.get("page_id", snapshot.get("page_id", ""))),
        page_name=snapshot.get("page_name", ""),
        start_date=ad_data.get("start_date", ""),
        end_date=ad_data.get("end_date"),  # Can be None
        is_active=ad_data.get("is_active", False),
        publisher_platforms=ad_data.get("publisher_platform", []),
        display_format=display_format,
        body_text=body_text,
        headline=headline,
        cta_type=snapshot.get("cta_type", ""),
        cta_text=snapshot.get("cta_text"),
        link_url=_extract_link_url(snapshot),
        image_urls=image_urls,
        video_urls=video_urls,
        video_preview_urls=video_preview_urls,
        is_dco=is_dco,
        is_catalog_template=is_catalog,
    )


def normalize_ads(response_json: dict, brand_id: str) -> list[AdRaw]:
    """
    Normalize all ads from a SearchAPI response to AdRaw objects.
    
    Args:
        response_json: Full SearchAPI response JSON
        brand_id: Internal brand identifier to associate with ads
        
    Returns:
        List of normalized AdRaw instances
    """
    ads_data = response_json.get("ads", [])
    
    if not ads_data:
        logger.debug(f"No ads found in response for brand_id={brand_id}")
        return []
    
    normalized = []
    for ad_data in ads_data:
        try:
            ad_raw = normalize_single_ad(ad_data, brand_id)
            normalized.append(ad_raw)
        except Exception as e:
            ad_id = ad_data.get("ad_archive_id", "unknown")
            logger.warning(f"Failed to normalize ad {ad_id} for {brand_id}: {e}")
            continue
    
    logger.info(f"Normalized {len(normalized)} ads for brand_id={brand_id}")
    return normalized


def fetch_meta_ads(
    page_id: str,
    country: str,
    start_date: date,
    end_date: date,
    api_key: Optional[str] = None,
    active_status: str = "all",
    timeout: float = DEFAULT_TIMEOUT,
) -> dict:
    """
    Fetch ads from SearchAPI.io Meta Ad Library endpoint.
    
    Args:
        page_id: Facebook page ID to fetch ads for
        country: Country code (e.g., "US")
        start_date: Start date for ad date range filter
        end_date: End date for ad date range filter
        api_key: SearchAPI API key (defaults to SEARCHAPI_API_KEY env var)
        active_status: Filter by active status ("active", "inactive", "all")
        timeout: Request timeout in seconds
        
    Returns:
        Raw JSON response from SearchAPI
        
    Raises:
        httpx.HTTPStatusError: If API returns an error status
        httpx.RequestError: If request fails
    """
    if api_key is None:
        api_key = os.environ.get("SEARCHAPI_API_KEY", "")
        if not api_key:
            raise ValueError("SEARCHAPI_API_KEY not provided and not found in environment")
    
    params = {
        "engine": "meta_ad_library",
        "page_id": page_id,
        "country": country,
        "active_status": active_status,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "api_key": api_key,
    }
    
    logger.info(f"Fetching ads for page_id={page_id}, country={country}, {start_date} to {end_date}")
    
    with httpx.Client(timeout=timeout) as client:
        response = client.get(SEARCHAPI_BASE_URL, params=params)
        response.raise_for_status()
        
        data = response.json()
        
        # Log summary info
        total_results = data.get("search_information", {}).get("total_results", 0)
        ads_returned = len(data.get("ads", []))
        logger.info(f"SearchAPI returned {ads_returned} ads (total_results: {total_results})")
        
        return data


def fetch_and_normalize_ads(
    page_id: str,
    brand_id: str,
    country: str = "US",
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    api_key: Optional[str] = None,
    days_back: int = 90,
) -> list[AdRaw]:
    """
    Convenience function to fetch and normalize ads in one call.
    
    Args:
        page_id: Facebook page ID
        brand_id: Internal brand identifier
        country: Country code (default: "US")
        start_date: Start date (default: days_back days ago)
        end_date: End date (default: today)
        api_key: SearchAPI API key
        days_back: Number of days to look back if dates not provided
        
    Returns:
        List of normalized AdRaw instances
    """
    from datetime import timedelta
    
    if end_date is None:
        end_date = date.today()
    if start_date is None:
        start_date = end_date - timedelta(days=days_back)
    
    response = fetch_meta_ads(
        page_id=page_id,
        country=country,
        start_date=start_date,
        end_date=end_date,
        api_key=api_key,
    )
    
    return normalize_ads(response, brand_id)
