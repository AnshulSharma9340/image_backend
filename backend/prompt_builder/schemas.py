"""
Pydantic request models for the campaign generation payload.
Production‑ready: strict validation, Pydantic v2, supports batch generation,
creative strategies, layout selection, and category override.
"""
from pydantic import BaseModel, Field, field_validator, model_validator
from typing import Optional, List


# ────────────────────────────────────────────────────────────────
# 1. Product Image Metadata
# ────────────────────────────────────────────────────────────────

class ProductImageMeta(BaseModel):
    filename: str = Field(..., description="Original filename with extension (e.g., 'drink.png')")
    content_type: str = Field(..., description="MIME type (e.g., 'image/png')")
    byte_size: int = Field(..., ge=0, le=20_000_000, description="File size in bytes (max 20 MB)")
    base64_stream_preview: str = Field(
        ...,
        description="Data URI of the image (e.g., 'data:image/png;base64,iVBOR...')",
    )

    @field_validator("base64_stream_preview")
    @classmethod
    def validate_data_uri(cls, v: str) -> str:
        """Ensure the string is a valid data URI with base64 payload."""
        if not v.startswith("data:"):
            raise ValueError("Must be a valid data URI starting with 'data:'")
        if ";base64," not in v:
            raise ValueError("Data URI must contain ';base64,'")
        return v

    @field_validator("content_type")
    @classmethod
    def validate_content_type(cls, v: str) -> str:
        allowed = {"image/png", "image/jpeg", "image/webp", "image/jpg"}
        if v not in allowed:
            raise ValueError(f"Content type must be one of {allowed}, got '{v}'")
        return v


# ────────────────────────────────────────────────────────────────
# 2. Brand Logo Metadata (optional)
# ────────────────────────────────────────────────────────────────

class BrandLogoMeta(BaseModel):
    filename: str = Field(..., description="Logo filename with extension")
    content_type: str = Field(..., description="MIME type (e.g., 'image/png')")
    byte_size: int = Field(..., ge=0, le=20_000_000)
    base64_stream_preview: str = Field(..., description="Data URI of the logo image")

    @field_validator("base64_stream_preview")
    @classmethod
    def validate_data_uri(cls, v: str) -> str:
        if not v.startswith("data:"):
            raise ValueError("Must be a valid data URI")
        if ";base64," not in v:
            raise ValueError("Data URI must contain ';base64,'")
        return v

    @field_validator("content_type")
    @classmethod
    def validate_content_type(cls, v: str) -> str:
        allowed = {"image/png", "image/jpeg", "image/webp", "image/svg+xml"}
        if v not in allowed:
            raise ValueError(f"Content type must be one of {allowed}, got '{v}'")
        return v


# ────────────────────────────────────────────────────────────────
# 3. Brand Context (campaign details)
# ────────────────────────────────────────────────────────────────

class BrandContext(BaseModel):
    theme_color: str = Field(
        ...,
        pattern=r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$",
        description="Hex color code (e.g., '#6366F1' or '#fff'). Used as accent lighting.",
        example="#6366F1",
    )
    tagline: str = Field(
        default="",
        max_length=200,
        description="Short brand tagline. If provided, the headline area will suit it.",
        example="Refresh Your World",
    )
    brand_description: str = Field(
        default="",
        max_length=1000,
        description="A concise description of the brand's identity and values.",
        example="A vibrant, modern beverage brand for young adventurers.",
    )
    campaign_description: str = Field(
        default="",
        max_length=1000,
        description="What this campaign is about. Used to create atmosphere.",
    )
    campaign_type: str = Field(
        default="",
        max_length=100,
        description="Campaign style (e.g., 'luxury', 'summer', 'sports', 'corporate'). Influences mood and quality keywords.",
        example="summer",
    )

    @field_validator("theme_color")
    @classmethod
    def normalise_hex(cls, v: str) -> str:
        """Ensure hex is uppercase and has 6 digits for consistency."""
        v = v.strip()
        if v.startswith("#"):
            v = v[1:]
        if len(v) == 3:
            v = "".join(c * 2 for c in v)
        return f"#{v.upper()}"


# ────────────────────────────────────────────────────────────────
# 4. Layout Zone Definitions
# ────────────────────────────────────────────────────────────────

class LayoutZoneDefinition(BaseModel):
    headline_zone: str = Field(
        default="top_left_55x25",
        description="Zone for headline text. Format: position_widthxheight (e.g., 'top_left_55x25').",
        example="top_left_55x25",
    )
    cta_zone: str = Field(
        default="bottom_right_35x12",
        description="Zone for call-to-action button. Format: position_widthxheight.",
        example="bottom_right_35x12",
    )

    @field_validator("headline_zone", "cta_zone")
    @classmethod
    def validate_zone_format(cls, v: str) -> str:
        """Ensure zone string has position_size like top_left_55x25."""
        parts = v.split("_")
        if len(parts) < 2:
            raise ValueError(f"Zone must be like 'position_size', got '{v}'")
        size_part = parts[-1]
        if "x" not in size_part:
            raise ValueError(f"Zone size must contain 'x' (e.g., '55x25'), got '{size_part}'")
        return v


# ────────────────────────────────────────────────────────────────
# 5. Engine Configuration
# ────────────────────────────────────────────────────────────────

class EngineConfiguration(BaseModel):
    target_variations: int = Field(
        default=4,
        ge=1,
        le=10,
        description="Number of image variations to generate. Batch mode enabled via feature flag.",
    )
    spatial_aspect_ratio: str = Field(
        default="1:1",
        pattern=r"^\d+:\d+$",
        description="Aspect ratio for the generated image (e.g., '1:1', '16:9').",
        example="1:1",
    )
    layout_aware_v2_zones: LayoutZoneDefinition = Field(
        default_factory=LayoutZoneDefinition,
        description="Definitions of the empty layout zones.",
    )
    layout_template: str = Field(
        default="auto",
        description="Layout template key. 'auto' lets the LLM decide. Other options: see config LAYOUT_TEMPLATES.",
        example="split_screen",
    )
    generation_quality: str = Field(
        default="high",
        description="Image quality: 'draft' (fast, lower quality) or 'high' (slower, best quality).",
        example="high",
    )

    @field_validator("generation_quality")
    @classmethod
    def validate_quality(cls, v: str) -> str:
        allowed = {"draft", "high", "ultra"}
        if v.lower() not in allowed:
            raise ValueError(f"Quality must be one of {allowed}, got '{v}'")
        return v.lower()

    @field_validator("layout_template")
    @classmethod
    def validate_layout_template(cls, v: str) -> str:
        # 'auto' is always valid; other values should exist in config (validate later if needed)
        return v


# ────────────────────────────────────────────────────────────────
# 6. Top‑Level Request
# ────────────────────────────────────────────────────────────────

class CampaignGenerateRequest(BaseModel):
    product_image_meta: ProductImageMeta
    brand_logo_meta: Optional[BrandLogoMeta] = Field(
        None,
        description="Optional brand logo for style injection (not text recognition).",
    )
    brand_context: BrandContext
    engine_configuration: EngineConfiguration

    # Manual override for testing – skips the static vision service
    category_override: Optional[str] = Field(
        None,
        description="Manually override the product category. If not set, the static vision service is used.",
        example="luxury watch",
    )

    # Optional strategy ID from the /creative-strategies endpoint
    strategy_id: Optional[str] = Field(
        None,
        description="If using a creative strategy, pass its ID here to tailor the prompt.",
        example="emotional_story",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "product_image_meta": {
                    "filename": "summer_drink.png",
                    "content_type": "image/png",
                    "byte_size": 1872727,
                    "base64_stream_preview": "data:image/png;base64,iVBORw0KGgo...",
                },
                "brand_logo_meta": None,
                "brand_context": {
                    "theme_color": "#6366F1",
                    "tagline": "Refresh Your World",
                    "brand_description": "A vibrant, modern beverage brand for young adventurers.",
                    "campaign_description": "Summer splash campaign",
                    "campaign_type": "summer",
                },
                "engine_configuration": {
                    "target_variations": 4,
                    "spatial_aspect_ratio": "1:1",
                    "layout_aware_v2_zones": {
                        "headline_zone": "top_left_55x25",
                        "cta_zone": "bottom_right_35x12",
                    },
                    "layout_template": "auto",
                },
                "category_override": None,
                "strategy_id": None,
            }
        }
    }