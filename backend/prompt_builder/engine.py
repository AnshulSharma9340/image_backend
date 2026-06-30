"""
Production‑grade Prompt Builder Engine.
- LLM‑first prompt generation (Groq)
- Multi‑variation batch generation
- Creative strategy agent (optional)
- Dynamic layout & style integration from new config
- Feature flag support
- Rule‑based negative prompt (with optional LLM fallback)
"""
import logging
from typing import Dict, List, Optional
from .schemas import BrandContext
from .config import settings
from .llm_service import LLMPromptService

logger = logging.getLogger(__name__)


class PromptBuilderEngine:
    """
    Builds high‑quality FLUX image generation prompts
    for premium marketing/ad campaigns.

    Uses the Groq LLM exclusively for text generation.
    Supports batch variations, creative strategies, and
    dynamic layout/style keywords from the new nested config.
    """

    def __init__(self, use_llm: bool = True):
        self.llm = LLMPromptService() if use_llm else None

    # ──────────────────────────────────────────────────────────────
    # Public API – Single Prompt
    # ──────────────────────────────────────────────────────────────

    def generate_layout_aware_prompt(
        self,
        context: BrandContext,
        category: str = None,
        aspect_ratio: str = "1:1",
        zones: Optional[Dict[str, str]] = None,
        layout_instruction: str = "Use a standard layout.",
        strategy_id: Optional[str] = None,
    ) -> str:
        """
        Generate a single positive prompt.
        (Kept for backward compatibility; for batch use generate_prompts.)
        """
        prompts = self.generate_prompts(
            context=context,
            category=category,
            aspect_ratio=aspect_ratio,
            zones=zones,
            layout_instruction=layout_instruction,
            num_variations=1,
            strategy_id=strategy_id,
        )
        return prompts[0]

    # ──────────────────────────────────────────────────────────────
    # Public API – Batch Generation
    # ──────────────────────────────────────────────────────────────

    def generate_prompts(
        self,
        context: BrandContext,
        category: str = None,
        aspect_ratio: str = "1:1",
        zones: Optional[Dict[str, str]] = None,
        layout_instruction: str = "Use a standard layout.",
        num_variations: int = 1,
        strategy_id: Optional[str] = None,
    ) -> List[str]:
        """
        Generate one or more positive prompts with controlled variation.
        - If num_variations == 1, returns a single‑element list.
        - If > 1, creates prompts with slightly different layout/style hints
          or different headline treatments.
        - Respects feature_flags.enable_batch_variation.
        """
        if category is None:
            category = settings.DEFAULT_PRODUCT_CATEGORY
        if zones is None:
            zones = settings.DEFAULT_ZONES

        if num_variations < 1:
            num_variations = 1

        # Build the base LLM context (without variation hints)
        base_llm_context = self._build_llm_context(
            context=context,
            category=category,
            aspect_ratio=aspect_ratio,
            zones=zones,
            layout_instruction=layout_instruction,
            strategy_id=strategy_id,
        )

        # If batch variation is disabled, always return a single prompt
        if not settings.feature_flags.enable_batch_variation:
            num_variations = 1

        prompts = []
        for i in range(num_variations):
            # Clone context so we can add variation hints per iteration
            llm_context = dict(base_llm_context)

            if num_variations > 1:
                # Slightly vary the instruction to get different outputs
                variation_hint = self._get_variation_hint(i, num_variations)
                llm_context["layout_instruction"] = (
                    llm_context.get("layout_instruction", "") + " " + variation_hint
                )

            prompt = self._call_llm(llm_context)
            prompts.append(prompt)

        return prompts

    # ──────────────────────────────────────────────────────────────
    # Creative Strategy Agent (Optional)
    # ──────────────────────────────────────────────────────────────

    def generate_creative_strategies(
        self,
        context: BrandContext,
        category: str = None,
        aspect_ratio: str = "1:1",
        zones: Optional[Dict[str, str]] = None,
    ) -> List[Dict[str, str]]:
        """
        If feature_flags.enable_creative_strategy_agent is True,
        generate 3 distinct creative directions (strategies).
        Each strategy contains:
          - id (a short key)
          - name (human‑readable)
          - description (detailed rationale)
          - sample_hook (example headline)
        """
        if not settings.feature_flags.enable_creative_strategy_agent:
            raise RuntimeError("Creative strategy agent is disabled via feature flags.")

        if category is None:
            category = settings.DEFAULT_PRODUCT_CATEGORY
        if zones is None:
            zones = settings.DEFAULT_ZONES

        llm_context = self._build_llm_context(
            context=context,
            category=category,
            aspect_ratio=aspect_ratio,
            zones=zones,
            layout_instruction="",  # not needed for strategy
        )

        # We'll ask the LLM for strategies using a separate system message.
        # For simplicity, we can reuse generate_prompt but with a special user prompt.
        # Here we'll build a dedicated call.
        strategy_system_message = (
            "You are a senior advertising strategist. Given a product and brand context, "
            "propose exactly 3 distinct creative strategies for a marketing campaign image. "
            "For each strategy, provide a short ID, a name, a detailed description, and a sample hook. "
            "Return ONLY a valid JSON array of objects with keys: id, name, description, sample_hook."
        )

        strategy_user_content = (
            f"Product category: {category}\n"
            f"Brand description: {context.brand_description or 'modern brand'}\n"
            f"Campaign type: {context.campaign_type or 'premium'}\n"
            f"Tagline: {context.tagline or 'none'}\n"
            f"Campaign description: {context.campaign_description or 'none'}\n"
        )

        # Use a dedicated LLM call with the strategy model if set
        strategy_model = settings.llm.strategy_model or settings.llm.model
        try:
            import json
            completion = self.llm.client.chat.completions.create(
                model=strategy_model,
                messages=[
                    {"role": "system", "content": strategy_system_message},
                    {"role": "user", "content": strategy_user_content},
                ],
                temperature=0.8,
                max_tokens=600,
            )
            raw = completion.choices[0].message.content.strip()
            # Attempt to parse JSON; if fails, fallback to hardcoded strategies
            strategies = json.loads(raw)
            if isinstance(strategies, list) and len(strategies) == 3:
                return strategies
        except Exception as e:
            logger.warning(f"Creative strategy generation failed: {e}")

        # Fallback strategies if LLM fails
        return [
            {
                "id": "emotional_story",
                "name": "Emotional Story",
                "description": "Focus on the human connection, nostalgia, or aspiration. Use warm, cinematic lighting and a personal moment.",
                "sample_hook": "This is where you rediscover yourself.",
            },
            {
                "id": "feature_focus",
                "name": "Feature Focus",
                "description": "Highlight the product's unique selling points with bold, clean visuals. Use technical precision and sleek design.",
                "sample_hook": "Engineered to perfection. Built for you.",
            },
            {
                "id": "lifestyle_aspiration",
                "name": "Lifestyle Aspiration",
                "description": "Show the product in a desirable, aspirational lifestyle setting. Make the viewer say 'I want that life'.",
                "sample_hook": "Live the moment. Own the experience.",
            },
        ]

    # ──────────────────────────────────────────────────────────────
    # Negative Prompt Generation
    # ──────────────────────────────────────────────────────────────

    def generate_negative_prompt(
        self,
        zones: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Rule‑based negative prompt. If feature flag enable_llm_negative_prompt
        is on, we could optionally use LLM, but the rule‑based is very effective.
        """
        if zones is None:
            zones = settings.DEFAULT_ZONES

        base = (
            "blurry, low quality, distorted, ugly, error, "
            "bad anatomy, extra limbs, unrealistic lighting, "
            "watermark, signature, "
            "cluttered background, messy, "
            "harsh lighting, oversaturated, cartoon, 3D render, plastic texture"
        )

        # DO NOT block intentional text, but suppress everything that makes it look cheap
        base += (
            ", unreadable text, jumbled letters, distorted text, "
            "grid, frame, border, photo frame, "
            "Arial, Calibri, generic fonts, plain white background, boring layout, "
            "simple text, basic design"
        )
        return base

    # ──────────────────────────────────────────────────────────────
    # Internal Helpers
    # ──────────────────────────────────────────────────────────────

    def _call_llm(self, llm_context: dict) -> str:
        """Call the LLM and return the generated prompt. Raises on failure."""
        if not self.llm or not self.llm.client:
            raise RuntimeError("Groq LLM is not available. Set GROQ_API_KEY and valid GROQ_MODEL.")
        prompt = self.llm.generate_prompt(llm_context)
        if not prompt or len(prompt) < 20:
            raise RuntimeError("LLM returned an empty or invalid prompt.")
        return prompt

    def _get_variation_hint(self, index: int, total: int) -> str:
        """
        Return a small variation instruction to encourage diversity
        across multiple prompts.
        """
        # Cycle through different hints based on index
        hints = [
            "Try a different headline treatment (e.g., neon vs. metallic).",
            "Change the background mood slightly (brighter, darker).",
            "Use a different font style for the subheadline.",
            "Vary the badge placement (near CTA vs. near product).",
            "Alter the CTA style (frosted glass vs. metallic pill).",
            "Shift the product angle slightly (slight tilt or rotation).",
        ]
        return hints[index % len(hints)]

    def _build_llm_context(
        self,
        context: BrandContext,
        category: str,
        aspect_ratio: str,
        zones: Dict[str, str],
        layout_instruction: str,
        strategy_id: Optional[str] = None,
    ) -> dict:
        """
        Creates a clean context dictionary for the Groq LLM.
        Includes dynamic campaign style keywords from the new config.
        """
        campaign_type = context.campaign_type or "premium"
        style_keywords = settings.CAMPAIGN_STYLE_KEYWORDS.get(
            campaign_type, settings.CAMPAIGN_STYLE_KEYWORDS["premium"]
        )

        # If a strategy is specified, we can inject a hint into the layout_instruction
        if strategy_id:
            strategy_hint = self._strategy_to_layout_hint(strategy_id)
            if strategy_hint:
                layout_instruction = f"{layout_instruction} {strategy_hint}"

        return {
            "category": category,
            "brand_description": context.brand_description,
            "campaign_type": campaign_type,
            "theme_color": self._hex_to_descriptive(context.theme_color),
            "tagline": context.tagline,
            "campaign_description": context.campaign_description,
            "aspect_ratio": aspect_ratio,
            "headline_zone": self._zone_to_natural(zones.get("headline_zone", "")),
            "cta_zone": self._zone_to_natural(zones.get("cta_zone", "")),
            "layout_instruction": layout_instruction,
            "campaign_style_keywords": style_keywords,
        }

    def _strategy_to_layout_hint(self, strategy_id: str) -> Optional[str]:
        """Convert a strategy ID into a brief layout/design hint."""
        hints = {
            "emotional_story": "Use warm, intimate lighting and a storytelling composition with a personal moment.",
            "feature_focus": "Use clean, technical styling with precise product detailing and minimal distractions.",
            "lifestyle_aspiration": "Show the product in a luxurious, aspirational setting with expansive backgrounds.",
        }
        return hints.get(strategy_id)

    # ── Zone / Colour helpers (unchanged, kept from original) ─────

    @staticmethod
    def _zone_to_natural(zone_str: str) -> str:
        if not zone_str or "_" not in zone_str:
            return "a reserved blank area"
        try:
            pos_part, size_part = zone_str.rsplit("_", 1)
            pos_clean = pos_part.replace("_", " ").lower()
            pos_map = {
                "top left": "top-left corner",
                "top right": "top-right corner",
                "bottom left": "bottom-left corner",
                "bottom right": "bottom-right corner",
                "center": "center",
            }
            pos_desc = pos_map.get(pos_clean, pos_clean)
            if "x" in size_part:
                w, h = size_part.split("x")
                size_desc = f"occupying ~{w}% width × {h}% height"
            else:
                size_desc = ""
            return f"{pos_desc} {size_desc}".strip()
        except Exception:
            return "a reserved blank area"

    @staticmethod
    def _hex_to_descriptive(hex_color: str) -> str:
        hex_color = hex_color.lstrip("#")
        try:
            r, g, b = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        except ValueError:
            return hex_color
        hue = _estimate_hue_name(r, g, b)
        luminance = 0.299 * r + 0.587 * g + 0.114 * b
        light = ("bright" if luminance > 200
                 else "" if luminance > 130
                 else "dark" if luminance > 70
                 else "very dark")
        warmth = "warm" if r > b + 40 else "cool" if b > r + 40 else "neutral"
        max_c, min_c = max(r, g, b), min(r, g, b)
        sat = ""
        if max_c > 0:
            saturation = (max_c - min_c) / max_c
            sat = "vivid" if saturation > 0.7 else "" if saturation > 0.3 else "muted"
        parts = [p for p in [light, warmth, sat] if p]
        if hue:
            parts.append(hue)
        return f"{' '.join(parts)} (#{hex_color})" if parts else f"#{hex_color}"


def _estimate_hue_name(r: int, g: int, b: int) -> str:
    max_c, min_c = max(r, g, b), min(r, g, b)
    if max_c == min_c:
        return ""
    if max_c == r:
        if g > 150 and b < 100: return "orange"
        if g > 100 and b < 80: return "red-orange"
        if g < 100 and b < 100: return "red"
        if b > g and b > 150: return "purplish-red"
        return "warm red"
    elif max_c == g:
        if r > 100 and b < 80: return "yellow-green"
        if b > r and b > 100: return "teal"
        return "green"
    else:
        if r > 150 and g < 100: return "purple"
        if r > 100 and g < 80: return "blue-violet"
        if g > 100 and r < 100: return "cyan"
        if g > r: return "light blue"
        return "blue"