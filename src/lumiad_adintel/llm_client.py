"""
Azure OpenAI LLM client for ad tagging and brand personalization.

This module provides functions to:
1. Tag individual ads with creative intelligence (hooks, value props, etc.)
2. Generate brand-level insights and personalization lines

Uses multimodal capabilities to analyze both text and images.
"""
import json
from typing import Optional, Tuple

from loguru import logger
from openai import AzureOpenAI
from pydantic import ValidationError

from lumiad_adintel.config import get_config, require_azure_openai_config
from lumiad_adintel.models import AdRaw, AdTag
from lumiad_adintel.searchapi_client import derive_creative_format


# Schema version for AdTag - increment when schema changes
SCHEMA_VERSION = 1

# Maximum number of images to send to the model
MAX_VISION_IMAGES = 3


# =============================================================================
# System prompts
# =============================================================================

AD_TAGGING_SYSTEM_PROMPT = """You are an advertising analyst specializing in DTC performance creative.
You will be given the text of a Meta ad (primary text, headline, CTA) and one or more images that represent the creative (either video frames or static images).
Use BOTH the text and the visuals to infer the ad's style, hooks, value propositions, and whether it looks like UGC (user/creator-generated-style) or polished brand content.

Apply your judgments to all ad formats (video, image, carousel, DCO/catalog), not only video. For example, a static lifestyle image with a person using the product can still be UGC-style.

Only use information you can actually see in the images or read in the text.
Do NOT invent performance metrics or made-up numbers.
If you are not sure about a field, set it to "unknown", [], or false as appropriate.

Output ONLY a single valid JSON object that matches the requested schema. Do not include comments or extra text."""


AD_TAGGING_USER_TEXT_TEMPLATE = """Here is an ad from a DTC brand.

[AD TEXT DATA]
body_text: "{body_text}"
headline: "{headline}"
cta_type: "{cta_type}"
display_format: "{display_format}"
creative_format: "{creative_format}"
link_url: "{link_url}"
page_name: "{page_name}"

You are also given up to 3 image(s) that represent the creative.
These may be:
- Frames from a video ad, or
- Static images from the ad creative.

Use BOTH the text and the image(s) to decide:
- Whether the ad looks like UGC/creator content vs polished brand/studio content
- Whether there are people on screen and roughly how many (in a typical single frame, NOT summed across all frames provided)
- Whether there is on-screen text (captions/supers)
- The hook, value props, and emotional tone
- The product category and any relevant topic tags

IMPORTANT: If multiple images/frames are provided, they may be different variants or frames from the same ad.
For visual fields (num_people_visible, has_human_face, has_on_screen_text), report what is typical for a SINGLE frame of this creative, not the sum or aggregate across all frames.

Now output a single JSON object with EXACTLY these fields:

{{
  "is_ugc_style": <true|false>,
  "has_human_face": <true|false>,
  "num_people_visible": <integer or 0 - the typical count in a SINGLE frame, not summed across frames>,
  "has_on_screen_text": <true|false>,

  "hook_type": "<one of: discount_first, social_proof, problem_agitate_solution, before_after, feature_first, comparison, urgency_fomo, other>",
  "hook_text_excerpt": "<short quote (<=20 words) taken from the start of the body_text or headline that best represents the hook>",

  "message_style": "<one of: testimonial, demo, how_to, narrative, offer_led, other>",

  "value_props": ["<list from: price, quality, convenience, health_outcome, design, trust, sustainability, performance, other>"],

  "primary_value_prop": "<one of the items in value_props, or 'unknown'>",

  "emotional_tone": "<one of: excitement, relief, aspiration, trust, fomo, curiosity, neutral, other>",

  "product_category": "<best guess short label like treadmill, massage chair, dumbbells, rowing machine, sofa, blender, unknown>",

  "topic_tags": [
    "<short semantic tags like 'home workout', 'joint pain', 'small spaces', 'busy parents'>"
  ],

  "funnel_stage_guess": "<one of: prospecting, retargeting, unknown>",

  "headline_style": "<question|statement|listicle|unknown>",

  "mentions_discount": <true|false>,
  "mentions_social_proof": <true|false>,
  "mentions_urgency": <true|false>,
  "mentions_guarantee": <true|false>
}}"""


# Fallback for text-only (no images)
AD_TAGGING_USER_TEXT_ONLY_NOTE = """
(Note: No images were provided for this ad. Base your analysis on the text only.
For visual fields like is_ugc_style, has_human_face, num_people_visible, has_on_screen_text,
set them to false or 0 unless the text very clearly implies otherwise.)
"""


# =============================================================================
# OpenAI Client
# =============================================================================

_openai_client: Optional[AzureOpenAI] = None


def get_openai_client() -> AzureOpenAI:
    """
    Get or create the Azure OpenAI client (singleton).
    
    Returns:
        Configured AzureOpenAI client
        
    Raises:
        ValueError: If Azure OpenAI is not configured
    """
    global _openai_client
    
    if _openai_client is None:
        config = require_azure_openai_config()
        _openai_client = AzureOpenAI(
            azure_endpoint=config.endpoint,
            api_key=config.api_key,
            api_version=config.api_version,
        )
        logger.info(f"Initialized Azure OpenAI client with endpoint: {config.endpoint}")
    
    return _openai_client


def reset_openai_client():
    """Reset the OpenAI client (useful for testing)."""
    global _openai_client
    _openai_client = None


# =============================================================================
# Media Extraction for Vision
# =============================================================================

def extract_media_for_vision(ad_raw: AdRaw, creative_format: str) -> list[str]:
    """
    Extract 1-3 image URLs best representing the ad creative for vision analysis.
    
    For video ads, use preview frames (thumbnails).
    For image ads, use the main images.
    For carousel ads, take first, middle, and last card images.
    
    Args:
        ad_raw: The ad to extract media from
        creative_format: Derived creative format (video, image, carousel, other)
        
    Returns:
        List of up to 3 image URLs, or empty list if no suitable images found
    """
    urls: list[str] = []
    
    if creative_format == "video":
        # For video ads, prefer video preview/thumbnail images
        if ad_raw.video_preview_urls:
            # Take up to 3 unique preview images (different frames/variants)
            seen = set()
            for url in ad_raw.video_preview_urls:
                if url not in seen:
                    seen.add(url)
                    urls.append(url)
                    if len(urls) >= MAX_VISION_IMAGES:
                        break
        
        # Fallback: use regular images if no video previews
        if not urls and ad_raw.image_urls:
            urls = ad_raw.image_urls[:MAX_VISION_IMAGES]
    
    elif creative_format == "carousel":
        # For carousel, take first, middle, and last images
        images = ad_raw.image_urls
        if images:
            n = len(images)
            if n == 1:
                urls = images[:1]
            elif n == 2:
                urls = images[:2]
            else:
                # First, middle, last
                middle_idx = n // 2
                urls = [images[0], images[middle_idx], images[-1]]
                # Deduplicate while preserving order
                seen = set()
                urls = [u for u in urls if not (u in seen or seen.add(u))]
    
    elif creative_format == "image":
        # For single image ads, use the primary image(s)
        if ad_raw.image_urls:
            urls = ad_raw.image_urls[:MAX_VISION_IMAGES]
        # Also check video previews in case it's a DCO that got classified as image
        elif ad_raw.video_preview_urls:
            urls = ad_raw.video_preview_urls[:MAX_VISION_IMAGES]
    
    else:
        # For "other" format, try any available images
        if ad_raw.image_urls:
            urls = ad_raw.image_urls[:MAX_VISION_IMAGES]
        elif ad_raw.video_preview_urls:
            urls = ad_raw.video_preview_urls[:MAX_VISION_IMAGES]
    
    return urls


# =============================================================================
# Prompt Building
# =============================================================================

def build_tagging_prompt(
    ad_raw: AdRaw, 
    creative_format: str
) -> Tuple[str, str]:
    """
    Build system and user prompts for ad tagging (text portion only).
    
    This is used for testing and backward compatibility.
    For the full multimodal message, use build_tagging_messages().
    
    Args:
        ad_raw: The ad to tag
        creative_format: Derived creative format (video, image, carousel, other)
        
    Returns:
        Tuple of (system_message, user_message_text)
    """
    # Handle None values gracefully
    headline = ad_raw.headline or ""
    link_url = ad_raw.link_url or ""
    
    user_message = AD_TAGGING_USER_TEXT_TEMPLATE.format(
        body_text=ad_raw.body_text,
        headline=headline,
        cta_type=ad_raw.cta_type,
        display_format=ad_raw.display_format,
        creative_format=creative_format,
        link_url=link_url,
        page_name=ad_raw.page_name,
    )
    
    return AD_TAGGING_SYSTEM_PROMPT, user_message


def build_tagging_messages(
    ad_raw: AdRaw,
    creative_format: str,
    image_urls: list[str],
) -> list[dict]:
    """
    Build the full messages array for multimodal ad tagging.
    
    Args:
        ad_raw: The ad to tag
        creative_format: Derived creative format
        image_urls: List of image URLs to include (from extract_media_for_vision)
        
    Returns:
        List of message dicts ready for chat.completions.create()
    """
    system_msg, user_text = build_tagging_prompt(ad_raw, creative_format)
    
    # If no images, add the text-only note
    if not image_urls:
        user_text += AD_TAGGING_USER_TEXT_ONLY_NOTE
    
    # Build user message content array (multimodal format)
    user_content: list[dict] = [
        {"type": "text", "text": user_text}
    ]
    
    # Add images
    for url in image_urls:
        user_content.append({
            "type": "image_url",
            "image_url": {"url": url}
        })
    
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_content},
    ]
    
    return messages


# =============================================================================
# Response Parsing
# =============================================================================

def parse_tagging_response(
    llm_response: dict,
    ad_id: str,
    brand_id: str,
    creative_format: str,
) -> AdTag:
    """
    Parse LLM response and create AdTag with code-added fields.
    
    Args:
        llm_response: Parsed JSON from LLM
        ad_id: Ad identifier from AdRaw
        brand_id: Brand identifier from AdRaw
        creative_format: Derived creative format
        
    Returns:
        Validated AdTag instance
        
    Raises:
        ValidationError: If LLM response has invalid enum values
    """
    # Build full AdTag data by adding code-managed fields
    tag_data = {
        **llm_response,
        "ad_id": ad_id,
        "brand_id": brand_id,
        "creative_format": creative_format,
        "schema_version": SCHEMA_VERSION,
    }
    
    # Handle missing optional fields with defaults
    tag_data.setdefault("hook_text_excerpt", None)
    tag_data.setdefault("primary_value_prop", "unknown")
    tag_data.setdefault("product_category", "unknown")
    tag_data.setdefault("topic_tags", [])
    tag_data.setdefault("value_props", [])
    
    # Validate and create AdTag (will raise ValidationError if invalid)
    return AdTag(**tag_data)


# =============================================================================
# Main Tagging Function
# =============================================================================

def derive_ad_creative_format(ad_raw: AdRaw) -> str:
    """
    Derive creative format from AdRaw using DCO-aware logic.
    
    Args:
        ad_raw: The ad to analyze
        
    Returns:
        One of: "video", "image", "carousel", "other"
    """
    return derive_creative_format(
        display_format=ad_raw.display_format,
        has_video=len(ad_raw.video_urls) > 0,
        num_cards=len(ad_raw.image_urls),  # Use image count as proxy for cards
        has_image=len(ad_raw.image_urls) > 0,
    )


def tag_ad(ad_raw: AdRaw, retry_on_parse_error: bool = True) -> AdTag:
    """
    Tag a single ad using multimodal LLM to derive creative intelligence.
    
    This function:
    1. Derives creative_format from the ad's media
    2. Extracts representative images for vision analysis
    3. Builds the multimodal tagging prompt
    4. Calls Azure OpenAI to get structured tags
    5. Parses response and returns validated AdTag
    
    Args:
        ad_raw: The ad to tag
        retry_on_parse_error: If True, retry once with stricter prompt on parse failure
        
    Returns:
        AdTag with all fields populated
        
    Raises:
        ValidationError: If LLM returns invalid enum values (after retry if enabled)
        Exception: If LLM API call fails
    """
    config = get_config()
    client = get_openai_client()
    
    # Derive creative format
    creative_format = derive_ad_creative_format(ad_raw)
    
    # Extract images for vision
    image_urls = extract_media_for_vision(ad_raw, creative_format)
    
    # Build multimodal messages
    messages = build_tagging_messages(ad_raw, creative_format, image_urls)
    
    logger.debug(
        f"Tagging ad {ad_raw.ad_id} (format={creative_format}, images={len(image_urls)})"
    )
    
    # Call LLM
    response = client.chat.completions.create(
        model=config.azure_openai.deployment_tagger,
        messages=messages,
        response_format={"type": "json_object"},
    )
    
    # Extract JSON response
    response_content = response.choices[0].message.content
    
    try:
        llm_json = json.loads(response_content)
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse LLM JSON for ad {ad_raw.ad_id}: {e}")
        raise
    
    # Parse and validate
    try:
        return parse_tagging_response(
            llm_response=llm_json,
            ad_id=ad_raw.ad_id,
            brand_id=ad_raw.brand_id,
            creative_format=creative_format,
        )
    except ValidationError as e:
        if retry_on_parse_error:
            logger.warning(
                f"Validation failed for ad {ad_raw.ad_id}, retrying with stricter prompt: {e}"
            )
            return _tag_ad_retry(ad_raw, creative_format, image_urls, config, client)
        raise


def _tag_ad_retry(
    ad_raw: AdRaw,
    creative_format: str,
    image_urls: list[str],
    config,
    client: AzureOpenAI,
) -> AdTag:
    """
    Retry tagging with a stricter JSON-only prompt.
    
    Args:
        ad_raw: The ad to tag
        creative_format: Already derived creative format
        image_urls: Already extracted image URLs
        config: App config
        client: OpenAI client
        
    Returns:
        AdTag instance
        
    Raises:
        ValidationError: If retry also fails validation
    """
    system_msg = """You are an advertising analyst. Output ONLY valid JSON matching the exact schema. Use ONLY the allowed enum values. No additional text."""
    
    _, user_text = build_tagging_prompt(ad_raw, creative_format)
    
    # Build user content with images
    user_content: list[dict] = [{"type": "text", "text": user_text}]
    for url in image_urls:
        user_content.append({
            "type": "image_url",
            "image_url": {"url": url}
        })
    
    response = client.chat.completions.create(
        model=config.azure_openai.deployment_tagger,
        messages=[
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_content},
        ],
        response_format={"type": "json_object"},
    )
    
    response_content = response.choices[0].message.content
    llm_json = json.loads(response_content)
    
    return parse_tagging_response(
        llm_response=llm_json,
        ad_id=ad_raw.ad_id,
        brand_id=ad_raw.brand_id,
        creative_format=creative_format,
    )


# =============================================================================
# Batch tagging
# =============================================================================

def tag_ads_batch(ads: list[AdRaw], continue_on_error: bool = True) -> list[AdTag]:
    """
    Tag multiple ads, optionally continuing on individual failures.
    
    Args:
        ads: List of ads to tag
        continue_on_error: If True, skip failed ads and continue
        
    Returns:
        List of successfully tagged ads
    """
    import time
    
    config = get_config()
    results = []
    
    for i, ad_raw in enumerate(ads):
        try:
            ad_tag = tag_ad(ad_raw)
            results.append(ad_tag)
            logger.info(f"Tagged ad {i+1}/{len(ads)}: {ad_raw.ad_id}")
        except Exception as e:
            logger.error(f"Failed to tag ad {ad_raw.ad_id}: {e}")
            if not continue_on_error:
                raise
        
        # Rate limiting delay
        if i < len(ads) - 1:
            time.sleep(config.llm_request_delay_seconds)
    
    logger.info(f"Tagged {len(results)}/{len(ads)} ads successfully")
    return results


# =============================================================================
# Brand insights and personalization
# =============================================================================

# Output word count limits
INSIGHTS_MAX_WORDS_BULLET = 35
INSIGHTS_MAX_WORDS_PERSONALIZATION = 40


BRAND_INSIGHTS_SYSTEM_PROMPT = """You are helping a founder write smart, respectful cold outreach to CMOs and Heads of Growth at DTC brands.
You have structured data about the brand's Meta ads over the last 60–90 days, including media format, UGC vs non-UGC, presence of people, hooks, value props, and product categories.

Your job:
1. Generate 2–3 short bullet insights that accurately describe patterns in their creatives.
2. Create exactly one personalization line that could appear in the first line of a cold email that's highly likely to be interesting/useful thereby getting the reader to read the email.

Be specific and observant, but not creepy. Do not mention that you scraped or programmatically analyzed their ads; just speak from human-like observation.
Do NOT invent performance metrics (no ROAS, CTR, CPA, etc.). Only refer to visible patterns (types of creatives, hooks, messages, formats, value props, product focus, etc.).
If patterns are weak because there are very few ads, mention that gently.

CRITICAL: You MUST output a JSON object with BOTH of these fields - do not omit either one:
{
  "insight_bullets": ["- First bullet...", "- Second bullet...", "- Optional third bullet..."],
  "personalization_line": "A single compelling observation about their creative strategy..."
}

Both fields are REQUIRED:
- insight_bullets: REQUIRED. 2-3 items, each starting with "- " and ≤35 words
- personalization_line: REQUIRED. ≤40 words, grounded in the data, not creepy

Do NOT return only insight_bullets without personalization_line. Both fields must be present."""


BRAND_INSIGHTS_USER_TEMPLATE = """Here is data about a DTC brand's Meta ads:

BRAND: {brand_name}

SUMMARY STATISTICS:
- Ads analyzed: {num_ads_sampled}
- Active ads: {num_active_ads}
- Video ads: {pct_video:.0%}
- Static ads (image/carousel): {pct_static:.0%}
- UGC-style content: {pct_ugc_style:.0%}
- Ads with people on screen: {pct_with_human_on_screen:.0%}

DOMINANT HOOK TYPES:
{dominant_hooks_text}

DOMINANT VALUE PROPS:
{dominant_value_props_text}

EXAMPLE ADS ({num_examples} samples):
{example_ads_text}

Based on this data, generate insight bullets and a personalization line.
Remember:
- Be specific and observant, referencing actual patterns you see
- Don't mention scraping or APIs
- Don't invent metrics like ROAS or CTR
- Personalization line should feel like a genuine observation, not salesy"""


def _format_dominant_hooks(hooks: list[dict]) -> str:
    """Format dominant hooks for prompt."""
    if not hooks:
        return "- No clear dominant hooks"
    lines = []
    for h in hooks[:5]:
        lines.append(f"- {h['hook_type']}: {h['share']:.0%}")
    return "\n".join(lines)


def _format_dominant_value_props(props: list[dict]) -> str:
    """Format dominant value props for prompt."""
    if not props:
        return "- No clear dominant value props"
    lines = []
    for p in props[:5]:
        lines.append(f"- {p['value_prop']}: {p['share']:.0%}")
    return "\n".join(lines)


def _format_example_ads(example_ads: list[dict]) -> str:
    """Format example ads for prompt."""
    if not example_ads:
        return "No example ads provided."
    
    lines = []
    for i, ad in enumerate(example_ads, 1):
        raw = ad.get("raw", {})
        tags = ad.get("tags", {})
        
        body_text = raw.get("body_text", "")
        # Truncate long body text
        if len(body_text) > 150:
            body_text = body_text[:150] + "..."
        
        ad_info = f"""
Ad {i}:
  Body: "{body_text}"
  Headline: "{raw.get('headline', 'N/A')}"
  Format: {tags.get('creative_format', raw.get('display_format', 'unknown'))}
  Hook: {tags.get('hook_type', 'unknown')}
  Value prop: {tags.get('primary_value_prop', 'unknown')}
  UGC-style: {tags.get('is_ugc_style', 'unknown')}
  Has human face: {tags.get('has_human_face', 'unknown')}
  Product category: {tags.get('product_category', 'unknown')}"""
        lines.append(ad_info.strip())
    
    return "\n".join(lines)


def build_insights_prompt(
    brand_summary: "BrandSummary",
    example_ads: list[dict],
) -> Tuple[str, str]:
    """
    Build system and user prompts for brand insights generation.
    
    Args:
        brand_summary: BrandSummary with aggregate stats
        example_ads: List of dicts with 'raw' and 'tags' keys
        
    Returns:
        Tuple of (system_message, user_message)
    """
    from lumiad_adintel.models import BrandSummary  # Import here to avoid circular
    
    user_message = BRAND_INSIGHTS_USER_TEMPLATE.format(
        brand_name=brand_summary.brand_name,
        num_ads_sampled=brand_summary.num_ads_sampled,
        num_active_ads=brand_summary.num_active_ads,
        pct_video=brand_summary.pct_video or 0,
        pct_static=brand_summary.pct_static or 0,
        pct_ugc_style=brand_summary.pct_ugc_style or 0,
        pct_with_human_on_screen=brand_summary.pct_with_human_on_screen or 0,
        dominant_hooks_text=_format_dominant_hooks(brand_summary.dominant_hook_types),
        dominant_value_props_text=_format_dominant_value_props(brand_summary.dominant_value_props),
        num_examples=len(example_ads),
        example_ads_text=_format_example_ads(example_ads),
    )
    
    return BRAND_INSIGHTS_SYSTEM_PROMPT, user_message


def parse_insights_response(llm_response: dict) -> dict:
    """
    Parse and validate LLM response for brand insights.
    
    Args:
        llm_response: Parsed JSON from LLM
        
    Returns:
        Dict with insight_bullets and personalization_line
        
    Raises:
        ValueError: If response is missing required fields
        KeyError: If required keys are missing
    """
    # Handle variations in key names
    bullets = None
    personalization = None
    
    # Try different key names for bullets
    for key in ["insight_bullets", "insights", "bullets", "insight_bullet"]:
        if key in llm_response:
            bullets = llm_response[key]
            break
    
    # Try different key names for personalization
    for key in ["personalization_line", "personalization", "personalisation_line", "personalisation"]:
        if key in llm_response:
            personalization = llm_response[key]
            break
    
    if bullets is None:
        raise KeyError("Missing 'insight_bullets' in LLM response")
    if personalization is None:
        raise KeyError("Missing 'personalization_line' in LLM response")
    
    # Ensure bullets is a list
    if isinstance(bullets, str):
        # LLM might have returned a single string - split by newlines
        bullets = [b.strip() for b in bullets.split("\n") if b.strip()]
    
    if not isinstance(bullets, list):
        raise ValueError("insight_bullets must be a list")
    if not isinstance(personalization, str):
        raise ValueError("personalization_line must be a string")
    
    # Handle LLM returning wrong number of bullets
    if len(bullets) < 2:
        logger.warning(f"Expected 2-3 bullets, got {len(bullets)} - LLM under-delivered")
    elif len(bullets) > 3:
        logger.warning(f"Expected 2-3 bullets, got {len(bullets)} - truncating to first 3")
        bullets = bullets[:3]  # Take first 3 (usually the most important)
    
    return {
        "insight_bullets": bullets,
        "personalization_line": personalization,
    }


def generate_brand_insights_and_personalization(
    brand_summary: "BrandSummary",
    example_ads: list[dict],
    max_retries: int = 3,
) -> dict:
    """
    Generate brand insights and personalization line using LLM (gpt-5.1).
    
    This function:
    1. Builds the insights prompt from BrandSummary + example ads
    2. Calls Azure OpenAI (gpt-5.1 deployment) to generate insights
    3. Parses and validates the response
    4. Retries up to max_retries times on parse failures
    
    Args:
        brand_summary: BrandSummary with aggregate stats
        example_ads: List of dicts with 'raw' and 'tags' keys representing sample ads
        max_retries: Maximum number of retry attempts for LLM format errors (default: 3)
        
    Returns:
        Dict with:
        - insight_bullets: List of 2-3 insight strings
        - personalization_line: Single personalization string
        
    Raises:
        ValueError: If LLM response is invalid after all retries
        Exception: If LLM API call fails
    """
    config = get_config()
    client = get_openai_client()
    
    # Build prompt
    system_msg, user_msg = build_insights_prompt(brand_summary, example_ads)
    
    logger.info(f"Generating insights for {brand_summary.brand_name} ({len(example_ads)} example ads)")
    
    last_error = None
    
    for attempt in range(max_retries):
        try:
            # Call LLM with summarizer deployment (gpt-5.1)
            # Note: GPT-5.1 only supports default temperature (1), so we don't pass custom temperature
            response = client.chat.completions.create(
                model=config.azure_openai.deployment_summarizer,
                messages=[
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": user_msg},
                ],
                response_format={"type": "json_object"},
            )
            
            # Extract JSON response
            response_content = response.choices[0].message.content
            
            try:
                llm_json = json.loads(response_content)
            except json.JSONDecodeError as e:
                logger.warning(f"Attempt {attempt + 1}/{max_retries}: Failed to parse JSON: {e}")
                last_error = e
                continue
            
            # Parse and validate
            try:
                result = parse_insights_response(llm_json)
                logger.info(f"Generated {len(result['insight_bullets'])} insight bullets for {brand_summary.brand_name}")
                return result
            except (KeyError, ValueError) as e:
                logger.warning(f"Attempt {attempt + 1}/{max_retries}: {e}")
                logger.warning(f"LLM response keys: {list(llm_json.keys())}")
                last_error = e
                continue
                
        except Exception as e:
            logger.warning(f"Attempt {attempt + 1}/{max_retries}: API error: {e}")
            last_error = e
            continue
    
    # All retries exhausted
    logger.error(f"Failed to generate insights after {max_retries} attempts for {brand_summary.brand_name}")
    raise ValueError(f"Failed after {max_retries} attempts: {last_error}")
