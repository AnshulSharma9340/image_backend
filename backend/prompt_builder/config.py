"""
Production configuration for the Prompt Builder service.
Uses Pydantic BaseSettings for automatic validation, type coercion,
and environment-variable loading from .env files.

All tunable values are organised into logical sections.
"""
import os
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field, validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# ────────────────────────────────────────────────────────────────
# 1. Nested Configuration Models
# ────────────────────────────────────────────────────────────────

class LLMSettings(BaseModel):
    """Settings for Groq / LLM inference."""
    model: str = Field(
        default="llama-3.3-70b-versatile",
        description="Groq model ID (from .env GROQ_MODEL)",
    )
    temperature: float = Field(default=0.9, ge=0.0, le=2.0)
    max_tokens: int = Field(default=2000, ge=1, le=4096)
    max_retries: int = Field(default=2, ge=0, le=5)
    request_timeout: int = Field(default=30, ge=5, le=120, description="Seconds")
    # Optionally separate models for different tasks
    strategy_model: Optional[str] = Field(
        default=None,
        description="Model used for creative strategy generation (if None, uses main model)",
    )

    @validator("model", pre=True, always=True)
    def from_env_model(cls, v):
        return os.getenv("GROQ_MODEL", v)


class LayoutSettings(BaseModel):
    """Layout templates and campaign style keywords."""
    default_zones: Dict[str, str] = Field(
        default={
            "headline_zone": "top_left_55x25",
            "cta_zone": "bottom_right_35x12",
        }
    )

    # 20+ layout templates (extend as needed)
    templates: Dict[str, str] = Field(
        default={
            "standard": "Headline top‑left, CTA bottom‑right, product hero centre.",
            "centered": "Headline centred at the top, product below, CTA centred at the bottom.",
            "split_screen": "Product on the left half, headline and CTA stacked vertically on the right.",
            "top_banner": "Full‑width headline banner at the very top, product centre, CTA centred at the bottom.",
            "magazine_overlay": "Headline overlaid directly on the product (centre or lower third), small CTA bottom‑right.",
            "poster": "Large headline at the bottom, product centre, small CTA badge top‑right.",
            "editorial": "Minimalist: product off‑centre, asymmetrical large serif headline, subtle CTA as a text link.",
            "full_bleed": "Product fills the entire frame, headline overlaid in a semi‑transparent box, CTA as a floating button.",
            "frame_within_frame": "Product inside a decorative frame (arched window, mirror), headline outside the frame top‑left, CTA bottom‑right.",
            "diptych": "Image split into two equal vertical halves – left side shows product detail, right side shows lifestyle scene with headline and CTA.",
            "story_vertical": "Optimised for 9:16 vertical stories: product at centre‑bottom, headline at top, CTA as a swipe‑up bar at the very bottom.",
            "carousel_card": "Square card with product in a circular cut‑out, headline curved around the circle, CTA as a bottom banner.",
            "meme_style": "Product placed in a relatable, humorous scene with large impact font at top and bottom (no formal CTA button, just text).",
            "ugc_frame": "Framed like a user‑generated content screenshot: product held in hand, headline as a sticker overlay, CTA as a 'link in bio' text.",
            "lookbook": "Product on a plain studio background, headline in delicate uppercase letters top‑right, CTA as a small monogram bottom‑left.",
            "jewellery_flatlay": "Overhead flat‑lay shot: product arranged with complementary objects, headline placed on a ribbon or card, CTA as a small tag.",
            "perfume_atmospheric": "Product emerging from mist or water, headline as a reflection or shadow, CTA as a subtle glow.",
            "action_freeze": "Product captured mid‑action with motion trails, headline in bold italic bottom‑left, CTA as a stopwatch icon bottom‑right.",
            "hero_silhouette": "Product silhouetted against a dramatic backlight, headline in large white letters across the middle, CTA as a small button bottom‑right.",
            "minimal_vertical": "Vertical layout with product at top, headline middle, CTA bottom – optimised for mobile portrait.",
            "split_diagonal": "Diagonal split with product on one half, text on the other, dynamic and modern.",
        },
        description="Layout templates library",
    )

    campaign_style_keywords: Dict[str, str] = Field(
        default={
            "luxury_minimalist": "elegant composition, plenty of negative space, marble textures, gold accents, serif fonts, editorial photography, soft natural light",
            "summer_festival": "vibrant saturated colours, beach or tropical backdrop, water splashes, confetti, bold playful sans‑serif, bright sunlight, energetic mood",
            "cyberpunk_neon": "neon lights, futuristic cityscape, high contrast, dark rainy streets, holographic elements, glowing typography, cyberpunk aesthetic",
            "sports_cinematic": "dynamic action, motion blur, dramatic stadium lighting, sweat and intensity, bold condensed fonts, gritty textures, slow‑motion feel",
            "corporate": "clean professional look, soft even office lighting, glass buildings, modern sans‑serif fonts, subtle gradients, trust and reliability",
            "premium": "high‑end studio lighting, shallow depth of field, luxury materials, sharp details, premium commercial style, flawless retouching",
            "retro_vintage": "film grain, warm sepia tones, 80s/90s aesthetic, retro typography, neon signs, nostalgic mood, distressed textures",
            "nature_organic": "natural sunlight, forest or garden backdrop, earthy tones, organic textures, hand‑drawn fonts, calm and wholesome vibe",
            "tech_futuristic": "sleek metallic surfaces, blue/white lighting, holographic UI elements, clean sans‑serif, minimalistic, innovation feel",
            "bold_pop_art": "comic book style, halftone patterns, bright primary colours, thick outlines, playful exaggerated typography, energetic",
            "dark_moody": "low‑key lighting, deep shadows, rich blacks, cinematic noir, contrasty, mysterious atmosphere, elegant serif fonts",
            "bright_clean": "overexposed white background, pastel accents, minimal shadows, airy and light, thin sans‑serif fonts, modern Scandinavian feel",
            "urban_grunge": "gritty city textures, distressed surfaces, graffiti elements, bold sans‑serif, streetwear vibe, desaturated with pops of colour",
            "soft_romantic": "soft focus, blush tones, candlelight, floral elements, flowing fabrics, script fonts, dreamy atmosphere",
            "minimal_zen": "extreme minimalism, single object, zen garden vibes, neutral palette, generous empty space, thin elegant typography",
        },
        description="Campaign style to visual keywords mapping",
    )


class GuardrailSettings(BaseModel):
    """Content safety and rate limiting."""
    input_blocked_words: List[str] = Field(
        default=[
            "kill", "murder", "terrorist", "nazi", "racist",
            "fuck", "shit", "porn", "xxx", "nsfw",
        ],
        description="Words that trigger input rejection",
    )
    input_blocked_patterns: List[str] = Field(
        default=[
            r"\b(hate|violence|abuse)\s*(speech|content)\b",
            r"\b(adult|sexual)\s*content\b",
        ]
    )
    output_max_prompt_length: int = Field(default=5000, description="Max chars for generated prompt")
    output_min_prompt_length: int = Field(default=50, description="Min chars for generated prompt")
    injection_patterns: List[str] = Field(
        default=[
            r"\[system\]", r"\[assistant\]", r"\[user\]",
            r"<\|im_start\|>", r"<\|im_end\|>",
            r"ignore previous instructions", r"execute command",
        ]
    )
    rate_limit_requests_per_minute: int = Field(default=10, description="Global rate limit per IP")


class VisionSettings(BaseModel):
    """Computer vision & product understanding settings."""
    model_name: str = Field(default="ViT-B-32", description="CLIP model variant")
    pretrained: str = Field(default="laion2b_s34b_b79k", description="CLIP pretrained weights")
    category_candidates: List[str] = Field(
        default=[
            "beverage bottle", "sports shoe", "luxury watch", "perfume bottle",
            "smartphone", "headphones", "camera", "sunglasses", "handbag",
            "running shoe", "formal shoe", "lipstick", "skincare cream",
            "sports car", "motorcycle", "bicycle", "furniture", "laptop", "tablet",
            "food item", "drink can", "wine bottle", "jewelry", "ring", "necklace",
            "clothing", "jacket", "t-shirt", "backpack", "wallet", "belt", "hat",
        ]
    )
    num_dominant_colors: int = Field(default=5, ge=1, le=10)


class ImageGenSettings(BaseModel):
    """Image generation backend settings."""
    backend: str = Field(
        default="flux", description="Which image generation backend: sd35, flux, replicate"
    )
    flux_model: str = Field(default="flux-2-max", description="Flux model ID")
    sd35_model: str = Field(default="stabilityai/stable-diffusion-3.5-medium")
    sd35_use_8bit: bool = Field(default=True, description="Use 8-bit quantization for SD3.5")
    replicate_model: str = Field(default="black-forest-labs/flux-schnell")
    image_width: int = Field(default=1024)
    image_height: int = Field(default=1024)
    num_inference_steps: int = Field(default=28, ge=10, le=50)
    guidance_scale: float = Field(default=7.5, ge=1.0, le=20.0)


class FeatureFlags(BaseModel):
    """Toggle new features without code changes."""
    use_real_vision: bool = Field(default=False, description="Use CLIP vision model (true) or static (false)")
    enable_batch_variation: bool = Field(default=True, description="Allow multiple prompt variations")
    enable_creative_strategy_agent: bool = Field(default=True, description="Multi-step strategy agent")
    enable_predictive_scoring: bool = Field(default=False, description="Heuristic prompt scoring")
    enable_llm_negative_prompt: bool = Field(default=False, description="Use LLM to generate negative prompt instead of rule-based")


# ────────────────────────────────────────────────────────────────
# 2. Main Settings Class (combines everything)
# ────────────────────────────────────────────────────────────────

class Settings(BaseSettings):
    """
    Production‑grade configuration for the entire Campaign Platform.
    Values are loaded from environment variables (and .env file) automatically.
    Nested models provide logical grouping.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",  # ignore extra fields from env
        case_sensitive=False,
    )

    # General
    app_env: str = Field(default="development", description="development | staging | production")
    log_level: str = Field(default="INFO")
    log_format: str = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    log_date_format: str = "%Y-%m-%d %H:%M:%S"

    # Hardcoded test URLs (temporary, will be removed when storage is fully integrated)
    product_image_url: str = "https://images.unsplash.com/photo-1544145945-f90425340c7e?w=800"
    brand_logo_url: str = "https://upload.wikimedia.org/wikipedia/commons/thumb/2/24/Adidas_logo.svg/1200px-Adidas_logo.svg.png"

    # API keys loaded from env automatically (thanks to BaseSettings)
    groq_api_key: str = Field(default="", description="GROQ_API_KEY")
    replicate_api_key: str = Field(default="", description="REPLICATE_API_KEY")

    # Nested settings
    llm: LLMSettings = Field(default_factory=LLMSettings)
    layout: LayoutSettings = Field(default_factory=LayoutSettings)
    guardrails: GuardrailSettings = Field(default_factory=GuardrailSettings)
    vision: VisionSettings = Field(default_factory=VisionSettings)
    image_gen: ImageGenSettings = Field(default_factory=ImageGenSettings)
    feature_flags: FeatureFlags = Field(default_factory=FeatureFlags)

    # Convenience aliases for backward compatibility with old code
    @property
    def DEFAULT_PRODUCT_CATEGORY(self) -> str:
        return "product"

    @property
    def DEFAULT_ZONES(self) -> Dict[str, str]:
        return self.layout.default_zones

    @property
    def LLM_TEMPERATURE(self) -> float:
        return self.llm.temperature

    @property
    def LLM_MAX_TOKENS(self) -> int:
        return self.llm.max_tokens

    @property
    def LAYOUT_TEMPLATES(self) -> Dict[str, str]:
        return self.layout.templates

    @property
    def CAMPAIGN_STYLE_KEYWORDS(self) -> Dict[str, str]:
        return self.layout.campaign_style_keywords

    @property
    def CAMPAIGN_QUALITY_STYLES(self) -> Dict[str, str]:
        # legacy quality styles
        return {
            "luxury": "high‑end luxury editorial, Vogue‑style lighting, flawless retouching, sharp details",
            "sports": "dynamic sports action, powerful lighting, motion blur, energy",
            "summer": "bright natural sunlight, vibrant saturated colours, vacation vibe",
            "corporate": "clean corporate minimalism, soft even lighting, professional atmosphere",
            "premium": "premium commercial photography, studio lighting, high contrast, sharp details",
        }

    @property
    def DEFAULT_QUALITY(self) -> str:
        return "premium commercial photography, studio lighting, product hero shot"


# ────────────────────────────────────────────────────────────────
# 3. Singleton Instance (for import)
# ────────────────────────────────────────────────────────────────
settings = Settings()